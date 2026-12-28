"""Visão dos Qwen3.5 MLX originais. Usa os tensores locais que mlx_lm omite ao carregar texto."""
import base64
import json
import math
from orchard_language import english, tr
from contextlib import contextmanager


def grid(pic):
    h,w=pic['rgbHeight'],pic['rgbWidth']
    if not all(type(v) is int and 32<=v<=640 and v%32==0 for v in (h,w)):
        raise ValueError(tr('Dimensões de imagem inválidas.', 'Invalid image size.'))
    return h//32,w//32


def cost(pictures):
    return sum(math.prod(grid(p))+2 for p in pictures)


def weights(path):
    # Ler apenas a torre de visão. Não carregar uma segunda cópia do modelo de linguagem.
    import mlx.core as mx
    import numpy as np
    result={}
    for file in sorted(path.glob('*.safetensors')):
        with file.open('rb') as f:
            length=int.from_bytes(f.read(8),'little')
            if not 0<length<32_000_000:
                raise ValueError(tr('Cabeçalho de modelo inválido.', 'Invalid model header.'))
            for name,d in json.loads(f.read(length)).items():
                if not name.startswith('vision_tower.'):
                    continue
                start,end=d['data_offsets']
                if d['dtype'] not in ('F16','BF16') or not 0<end-start<=128*1024**2:
                    raise ValueError(tr('Pesos de visão incompatíveis.', 'Incompatible vision weights.'))
                f.seek(8+length+start)
                a=np.frombuffer(f.read(end-start),dtype='<u2').reshape(d['shape'])
                dtype=mx.bfloat16 if d['dtype']=='BF16' else mx.float16
                result[name[13:]]=mx.array(a).view(dtype)
    return result


def rotate(x,cos,sin):
    import mlx.core as mx
    a,b=mx.split(x,2,axis=-1)
    return mx.concatenate([a*cos-b*sin,b*cos+a*sin],axis=-1).astype(x.dtype)


def encode(pic,cfg,params):
    import mlx.core as mx
    import mlx.nn as nn
    import numpy as np
    h,w=grid(pic)
    c=cfg['hidden_size']
    heads=cfg['num_heads']
    d=c//heads
    # Dois fotogramas iguais e blocos contíguos de 2 × 2 patches.
    pixels=np.frombuffer(base64.b64decode(pic['rgb'],validate=True),dtype=np.uint8)
    patches=pixels.reshape(h,2,16,w,2,16,3).transpose(0,3,1,4,2,5,6).reshape(-1,768)
    proj=params['patch_embed.proj.weight']
    x=(mx.array(patches)/127.5-1).astype(proj.dtype)
    x=x @ proj.sum(axis=1).reshape(c,-1).T+params['patch_embed.proj.bias']
    def ordered(a):
        return a.reshape(h,2,w,2).transpose(0,2,1,3).reshape(-1)
    y,z=map(ordered,np.indices((2*h,2*w)))
    pos=params['pos_embed.weight']
    side=math.isqrt(pos.shape[0])
    ay=y*(side-1)/(2*h-1)
    az=z*(side-1)/(2*w-1)
    interp=0
    for iy,wy in ((np.floor(ay),1-ay%1),(np.ceil(ay),ay%1)):
        for iz,wz in ((np.floor(az),1-az%1),(np.ceil(az),az%1)):
            idx=mx.array((iy*side+iz).astype('int32'))
            interp=interp+pos[idx]*mx.array((wy*wz).astype('float32'))[:,None]
    x=x+interp.astype(x.dtype)
    freq=10000**(-np.arange(d//4)/(d//4))
    angles=mx.array(np.concatenate([y[:,None]*freq,z[:,None]*freq],axis=1).astype('float32'))
    cos,sin=mx.cos(angles),mx.sin(angles)
    def norm(a,key):
        return mx.fast.layer_norm(a,params[key+'.weight'],params[key+'.bias'],1e-6)
    def linear(a,key):
        return mx.addmm(params[key+'.bias'],a,params[key+'.weight'].T)
    for i in range(cfg['depth']):
        b=f'blocks.{i}.'
        qkv=linear(norm(x,b+'norm1'),b+'attn.qkv').reshape(-1,3,heads,d).transpose(1,2,0,3)
        q,k,v=(qkv[j][None] for j in range(3))
        attn=mx.fast.scaled_dot_product_attention(rotate(q,cos,sin),rotate(k,cos,sin),v,scale=d**-0.5)
        x=x+linear(attn.transpose(0,2,1,3).reshape(-1,c),b+'attn.proj')
        x=x+linear(nn.gelu_approx(linear(norm(x,b+'norm2'),b+'mlp.linear_fc1')),b+'mlp.linear_fc2')
        if i%4==3:
            mx.eval(x)
    merged=norm(x,'merger.norm').reshape(-1,4*c)
    features=linear(nn.gelu(linear(merged,'merger.linear_fc1')),'merger.linear_fc2')
    mx.eval(features)
    return features


def layout(tokens,start,pictures,cfg):
    """Posições temporais, verticais e horizontais dos tokens de imagem."""
    seq=tokens[:start]
    positions=[(i,i,i) for i in range(start)]
    cursor=start
    spans=[]
    for pic in pictures:
        h,w=grid(pic)
        seq.append(cfg['vision_start_token_id'])
        positions.append((cursor,)*3)
        cursor+=1
        spans.append((len(seq),len(seq)+h*w))
        seq.extend([cfg['image_token_id']]*(h*w))
        positions.extend((cursor,cursor+y,cursor+x) for y in range(h) for x in range(w))
        cursor+=max(h,w)
        seq.append(cfg['vision_end_token_id'])
        positions.append((cursor,)*3)
        cursor+=1
    shift=len(seq)-cursor
    seq.extend(tokens[start:])
    positions.extend((i-shift,)*3 for i in range(len(positions),len(seq)))
    return seq,positions,shift,spans


def spatial_rope(original,angles,shift):
    import mlx.core as mx
    cos,sin=mx.cos(angles),mx.sin(angles)
    width=angles.shape[-1]*2
    def apply(x,offset=0):
        if offset>=angles.shape[0]:
            return original(x,offset=offset-shift)
        s=slice(offset,offset+x.shape[-2])
        y=rotate(x[...,:width],cos[s],sin[s])
        return mx.concatenate((y,x[...,width:]),axis=-1)
    return apply


@contextmanager
def visual_prompt(engine,tokens,pictures,emit):
    import mlx.core as mx
    import numpy as np
    config=engine.config
    mark=engine.tokenizer.encode('<|im_start|>user\n',add_special_tokens=False)
    starts=[i+len(mark) for i in range(len(tokens)) if tokens[i:i+len(mark)]==mark]
    if not starts or not config.get('vision_config'):
        raise ValueError(tr('O modelo não suporta a leitura visual desta imagem.', 'The model does not support visual analysis of this image.'))
    ids,coords,shift,spans=layout(tokens,starts[-1],pictures,config)
    rope=config['text_config']['rope_parameters']
    # As frequências de altura e largura são intercaladas com as temporais.
    sections=rope['mrope_section']
    axes=np.zeros(sum(sections),dtype='int32')
    for axis in (1,2):
        axes[axis:sections[axis]*3:3]=axis
    freqs=rope['rope_theta']**(-np.arange(len(axes))/len(axes))
    angles=mx.array((np.asarray(coords)[:,axes]*freqs).astype('float32'))
    saved=[]
    engine.cache=None
    engine.prefix=[]
    try:
        for layer in engine.model.model.layers:
            if not layer.is_linear:
                a=layer.self_attn
                saved.append((a,a.rope))
                a.rope=spatial_rope(a.rope,angles,shift)
        emit('notice',text=tr('Análise visual local · ', 'Local vision analysis · ')+str(len(pictures))+(' imagem' if len(pictures)==1 else ' imagens'))
        params=weights(engine.path)
        embed=engine.model.model.embed_tokens
        blocks=[]
        begin=0
        for (start,end),pic in zip(spans,pictures):
            text=embed(mx.array(ids[begin:start]))
            blocks.extend([text,encode(pic,config['vision_config'],params).astype(text.dtype)])
            begin=end
        del params
        blocks.append(embed(mx.array(ids[begin:])))
        vectors=mx.concatenate(blocks,axis=0)[None]
        mx.eval(vectors)
        mx.clear_cache()
        # Deixar só tokens de texto para o primeiro passo de descodificação.
        yield engine.prefill(ids,emit,vectors)
    finally:
        for attn,original in saved:
            attn.rope=original
        engine.cache=None
        engine.prefix=[]
        mx.clear_cache()

"""Reconhecer pastas MLX pelos metadados, sem carregar os tensores ou código do modelo."""
from orchard_language import tr
from functools import lru_cache
import json
import os
import re
import stat
import unicodedata


FAMILIES = {
    'llama': 'Llama', 'mistral': 'Mistral', 'qwen2': 'Qwen 2', 'qwen3': 'Qwen 3',
    'gemma': 'Gemma', 'gemma2': 'Gemma 2', 'gemma3_text': 'Gemma 3', 'phi3': 'Phi 3',
}
_NAME = re.compile(r'[\w][\w .()+-]{0,95}')
_BLOCKED = ('.py', '.pyc', '.so', '.dylib', '.bin', '.pt', '.pth', '.ckpt', '.pkl', '.pickle', '.gguf')
_MIB = 1024**2


def _check(condition):
    if not condition:
        raise ValueError(tr('Pasta MLX incompatível.', 'Incompatible MLX folder.'))


def _read(path, limit, *, prefix=False):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        info = os.fstat(stream.fileno())
        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        _check(prefix or info.st_size <= limit)
        return stream.read(limit)


def _settings(folder, name):
    data = json.loads(_read(folder / name, 2 * _MIB))
    _check(isinstance(data, dict))
    for key in ('auto_map', 'trust_remote_code', 'model_file', 'chat_template_type',
                'tool_parser_type', 'custom_pipelines'):
        _check(not data.get(key))
    for key, value in data.items():
        if key.endswith(('_file', '_files')) and value:
            _check(isinstance(value, str) and value in ('merges.txt', 'vocab.json',
                   'tokenizer.json', 'tokenizer.model', 'added_tokens.json', 'special_tokens_map.json',
                   'chat_template.jinja'))
    return data


def _weights(folder, files):
    names = {name for name in files if name.lower().endswith('.safetensors')}
    index = 'model.safetensors.index.json'
    if names != {'model.safetensors'}:
        _check(names and index in files)
        count = len(names)
        _check(names == {f'model-{n:05d}-of-{count:05d}.safetensors' for n in range(1, count+1)})
    if index in files:
        data = json.loads(_read(folder / index, 8 * _MIB))
        _check(isinstance(data, dict) and isinstance(data.get('weight_map'), dict))
        # Os valores são nomes exatos dos ficheiros regulares encontrados. Nunca os
        # usar para construir caminhos fornecidos pelo índice.
        _check(set(data['weight_map'].values()) == names)
    for name in names:
        prefix = _read(folder / name, 9, prefix=True)
        length = int.from_bytes(prefix[:8], 'little')
        _check(prefix[8:] == b'{' and 2 <= length <= 100_000_000 and length + 8 < files[name])


@lru_cache(maxsize=128)
def _inspect(folder, stamp):
    files = {name: size for name, size, *_ in stamp}
    _check(0 < files.get('tokenizer.json', 0) <= 128 * _MIB)
    _check(_read(folder / 'tokenizer.json', 128, prefix=True).lstrip().startswith(b'{'))
    _check('tokenizer_config.json' in files and 'config.json' in files)
    config = _settings(folder, 'config.json')
    family = FAMILIES[config['model_type']]
    _check(not config.get('vision_config') and not config.get('audio_config'))
    tokenizer = _settings(folder, 'tokenizer_config.json')
    if 'chat_template.jinja' in files:
        _check(_read(folder / 'chat_template.jinja', _MIB).decode().strip())
    else:
        template = tokenizer.get('chat_template')
        # Há tokenizadores que guardam um conjunto de variantes com nome.
        if isinstance(template, list):
            template = next((t.get('template') for t in template
                             if isinstance(t, dict) and t.get('name') == 'default'), None)
        if isinstance(template, dict):
            template = template.get('default')
        _check(isinstance(template, str) and template.strip())
    _weights(folder, files)
    return family, sum(files.values())


def inspect_model(base, name):
    """Unicamente subpastas diretas. A cache caduca ao trocar um ficheiro da pasta."""
    if (not _NAME.fullmatch(unicodedata.normalize('NFC', name)) or name.endswith(('.', ' ')) or '..' in name
            or name.casefold() in ('4-heretic', '9-abliterated')):
        return None
    folder = base / name
    try:
        _check(folder.resolve(strict=True) == folder and folder.is_dir())
        stamp = []
        with os.scandir(folder) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode) and entry.name in ('.cache', '.git'):
                    continue
                _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and len(stamp) < 512)
                _check(not entry.name.lower().endswith(_BLOCKED))
                stamp.append((entry.name, info.st_size, info.st_ino, info.st_mtime_ns, info.st_ctime_ns))
        family, size = _inspect(folder, tuple(sorted(stamp)))
        return dict(label=name, detail=tr(f'MLX · {family} · Só texto', f'MLX · {family} · Text only'), engine='MLX',
                    family=family, size=size, textOnly=True)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        return None


def discover(base):
    try:
        if base.resolve(strict=True) != base:
            return {}
        names = sorted(os.listdir(base), key=str.casefold)
    except (OSError, RuntimeError):
        return {}
    return {name: item for name in names if (item := inspect_model(base, name))}

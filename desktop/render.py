"""Gerar a variante da interface ao empacotar, sem modificar os recursos do Mac."""
import json
from pathlib import Path
import shutil
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PC = ROOT / 'desktop'
VERSION = '2.4.0'


def render(target):
    ui = target / 'ui'
    shutil.copytree(ROOT / 'ui', ui, dirs_exist_ok=True)
    for name in ('main.cjs', 'preload.cjs'):
        shutil.copyfile(PC / name, target / name)
    for name in ('bridge.js','setup.js','desktop.css'):
        shutil.copyfile(PC / name, ui / name)
    with Image.open(ROOT / 'Orchard.icns') as icon:
        icon.thumbnail((256,256))
        icon.save(target / 'icon.png')
    package = dict(name='orchard-ai',productName='Orchard AI',version=VERSION,main='main.cjs')
    (target / 'package.json').write_text(json.dumps(package),encoding='utf-8')

    def replace(name, *pairs):
        file = ui / name
        text = file.read_text(encoding='utf-8')
        for src, dst in pairs:
            if src not in text:
                raise ValueError(f'Atualiza a adaptação de {name} para {src!r}.')
            text = text.replace(src,dst)
        file.write_text(text,encoding='utf-8')

    replace('index.html', ('<script defer src="app.js">',
            '<link rel="stylesheet" href="desktop.css">\n  <script defer src="bridge.js"></script>\n  <script defer src="setup.js"></script>\n  <script defer src="app.js">'))
    replace('app.js', ("model.disabled=!!busy||sending||!state.models.length","model.disabled=!!busy||sending"),
        ("case 'model':", """case 'desktopModels':return desktopModels()
    case 'setupOpen':return pcSetup.open()
    case 'model':
      if(!state.models.length)return pcSetup.open()"""),
        ("state.prefs.model===m]));break", "state.prefs.model===m]).concat([['setupOpen','cpu','Modelos e componentes']]));break"),
        ("const vision=['4','9'].includes(state.prefs.model)", "const vision=!!state.prefs.model"),
        ("Imagens e texto · Análise local","Imagens · A análise visual depende do modelo local"),
        ("Este modelo usa apenas o texto reconhecido. Escolhe o 4B ou 9B original para ver as imagens.","Escolhe um modelo com visão."),
        ("id||'Qwen3.5'","id||'Local'"), ("e.metaKey","e.ctrlKey"))
    replace('vault.js', ("""if(!state.models.length)showToast('Não encontrei os modelos locais. Verifica a pasta dos modelos Qwen.')""",
            """if(!state.models.length){
    if(!state.prefs.pcWelcome&&!modal.open)await pcSetup.open(true)
    else showToast('Para configurar o Ollama, escolhe «Sem modelos» no canto superior direito.')
  }"""))
    replace('tools.js', ('Comando zsh','Comando'), ('Terminal · zsh',"${esc(p.engine||'Terminal')}"),
        ("warning='Sem rede nem privilégios", "warning=esc(p.warning)||'Sem rede nem privilégios"),
        ("o Lixo do Mac. Podes recuperá-lo no Finder enquanto estiver no Lixo.", "o Lixo do sistema e pode ser recuperado enquanto lá estiver."))
    replace('programmer.js', ("folder.split('/').pop()", r"folder.split(/[\\/]/).pop()"),
        ("model.hidden=!state.models.includes('9')||state.prefs.model.startsWith('9')","model.hidden=true"))
    data = r'%LOCALAPPDATA%\Orchard AI' if sys.platform=='win32' else '$XDG_DATA_HOME/orchard-ai (por omissão ~/.local/share/orchard-ai)'
    replace('studio.js', ('Orchard AI 2.2.1','Orchard AI '+VERSION),
        ('~/Library/Application Support/Orchard AI',data.replace('\\','\\\\')),
        ('<small id="modelDetail"></small>', '''<small id="modelDetail"></small>
      <div class="desktopGuide"><small>Compara modelos de acordo com o teu computador e configura as ferramentas locais.</small>
      <div class="line"><button class="secondary" data-a="setupOpen">Modelos e componentes</button>
      <button class="secondary" data-a="desktopModels">Atualizar lista</button></div></div>'''),
        ('Os modelos originais 4B e 9B analisam imagens. As variantes de texto recebem o texto reconhecido no Mac.',
         'Usa um modelo com visão para interpretar imagens. O Tesseract permite extrair texto localmente.'),
        ('O Orchard liberta o modelo após 5 minutos de inatividade e antes de gerar imagens.',
         'O Orchard pede ao Ollama para libertar o modelo no fim da resposta.'),
        ("r.available?'DreamShaper v8 · Gerador local disponível.':'Gerador opcional ausente. Consulta o guia de instalação.'",
         "(r.ocr?'OCR disponível. ':'OCR opcional ausente. ')+(r.available?'Stable Diffusion disponível.':r.help)"),
        ('O gerador opcional precisa do Draw Things CLI e do modelo DreamShaper v8 instalados neste Mac. Consulta a secção Imagens do guia Começar.md.',
         '${esc(support.help)}'),
        ('com o Qwen 4B','com o modelo escolhido'), ('DreamShaper v8','Stable Diffusion'))
    for file in ui.iterdir():
        if file.suffix not in ('.html','.js') or file.name.endswith('.min.js'):
            continue
        text = file.read_text(encoding='utf-8')
        for src,dst in [('⇧⌘','Ctrl+Shift+'),('⌘','Ctrl+'),('Mac M1','computador'),('Mac','computador'),
                        ('o Qwen','o modelo'),('O Qwen','O modelo')]:
            text = text.replace(src,dst)
        file.write_text(text,encoding='utf-8')


if __name__ == '__main__':
    render(ROOT / 'build/desktop/app')

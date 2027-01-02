"""Gerar a variante da interface ao empacotar, sem modificar os recursos do Mac."""
import json
from pathlib import Path
import shutil
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PC = ROOT / 'desktop'
VERSION = '3.7.0'


def render(target):
    ui = target / 'ui'
    shutil.copytree(ROOT / 'ui', ui, dirs_exist_ok=True)
    shutil.copyfile(ROOT / 'LICENSE.txt', ui / 'Orchard-AI-LICENSE.txt')
    for name in ('main.cjs', 'preload.cjs', 'agents.cjs', 'access.cjs', 'language.cjs'):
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

    replace('index.html', ("base-uri 'none'", "media-src blob:; base-uri 'none'"), ('<script defer src="app.js">',
            '<link rel="stylesheet" href="desktop.css">\n  <script defer src="bridge.js"></script>\n  <script defer src="setup.js"></script>\n  <script defer src="app.js">'))
    replace('app.js',
        ("case 'model':", """case 'desktopModels':return desktopModels()
    case 'setupOpen':return pcSetup.open()
    case 'model':"""),
        ("const vision=['4','9'].includes(state.prefs.model)", "const vision=!!state.prefs.model"),
        ("Imagens e texto · Análise local","Imagens · A análise visual depende do modelo local"),
        ("Este modelo usa apenas o texto reconhecido. Escolhe o 4B ou 9B original para ver as imagens.","Escolhe um modelo com visão."),
        ("Images and text · Local analysis","Images · Visual analysis depends on the local model"),
        ("This model can only read extracted text. Choose the original 4B or 9B model for image analysis.","Choose a vision model."),
        ("id||'Qwen3.5'","id||'Local'"), ("e.metaKey","e.ctrlKey"))
    replace('vault.js', ("""if(!state.models.length)showToast(uiText('Não encontrei os modelos locais. Verifica a pasta dos modelos Qwen.','No local models found. Check your Qwen models folder.'))""",
            """if(!state.models.length){
    if(!state.prefs.pcWelcome&&!modal.open)await pcSetup.open(true)
    else showToast(uiText('Para configurar o Ollama, escolhe «Sem modelos» no canto superior direito.','To set up Ollama, choose “No models” at the top right.'))
  }"""))
    replace('programmer.js', ("folder.split('/').pop()", r"folder.split(/[\\/]/).pop()"),
        ("model.hidden=state.prefs.autoModel||!state.models.includes('9')||state.prefs.model.startsWith('9')","model.hidden=true"))
    data = r'%LOCALAPPDATA%\Orchard AI' if sys.platform=='win32' else '$XDG_DATA_HOME/orchard-ai (por omissão ~/.local/share/orchard-ai)'
    english_data = data.replace('por omissão', 'default')
    replace('studio.js', ('Orchard AI 3.7.0','Orchard AI '+VERSION),
        ('stored in ~/Library/Application Support/Orchard AI','stored in '+english_data.replace('\\','\\\\')),
        ('~/Library/Application Support/Orchard AI',data.replace('\\','\\\\')),
        ('<div class="modelTools">', '''<div class="modelTools">
        <button class="secondary" data-a="setupOpen">${uiText('Modelos e componentes','Models and components')}</button>
        <button class="secondary" data-a="desktopModels">${uiText('Atualizar lista','Refresh list')}</button>'''),
        ('Os modelos originais 4B e 9B analisam imagens. As variantes de texto recebem o texto reconhecido no Mac.',
         'Usa um modelo com visão para interpretar imagens. O Tesseract permite extrair texto localmente.'),
        ('The original 4B and 9B models can analyze images. Text models receive the text recognized on this Mac.',
         'Choose a vision model to interpret images. Tesseract can extract text locally.'),
        ('r.available?uiText("DreamShaper v8 · Gerador local disponível.","DreamShaper v8 · Local generator available."):'
         'uiText("Gerador opcional ausente. Consulta o guia de instalação.","Optional generator not installed. See the installation guide.")',
         '(r.ocr?uiText("OCR disponível. ","OCR available. "):uiText("OCR opcional ausente. ","Optional OCR not installed. "))+'
         '(r.available?uiText("Stable Diffusion disponível.","Stable Diffusion available."):r.help)'),
        ('${uiText("O gerador opcional precisa do Draw Things CLI e do modelo DreamShaper v8 instalados neste Mac. Consulta a secção Imagens do guia Começar.md.",'
         '"The optional generator requires the Draw Things CLI and DreamShaper v8 on this Mac. See Images in Começar.md.")}',
         '${esc(support.help)}'),
        ('com o Qwen 4B','com o modelo escolhido'), ('with Qwen 4B','with the selected model'),
        ('DreamShaper v8','Stable Diffusion'))
    for file in ui.iterdir():
        if file.suffix not in ('.html','.js') or file.name.endswith('.min.js'):
            continue
        text = file.read_text(encoding='utf-8')
        for src,dst in [('⇧⌘','Ctrl+Shift+'),('⌘','Ctrl+'),('Mac M1','computador'),
                        ('this Mac','this computer'),('the Mac','this computer'),('on Mac','on this computer'),
                        ('neste Mac','neste computador'),('deste Mac','deste computador'),
                        ('no Mac','no computador'),('do Mac','do computador'),
                        ('o Qwen','o modelo'),('O Qwen','O modelo')]:
            text = text.replace(src,dst)
        file.write_text(text,encoding='utf-8')


if __name__ == '__main__':
    render(ROOT / 'build/desktop/app')

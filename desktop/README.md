# Orchard AI 2.3.0 para Windows e Linux

O Orchard abre numa janela própria. Podes conversar, pesquisar na biblioteca, ditar e trabalhar com ficheiros sem abrir um navegador. Quando escolhes uma ligação externa, o Orchard pede ao sistema que a abra no navegador habitual.

## Abrir e atualizar

Descarrega o pacote x64 do teu sistema e extrai **a pasta completa**. O executável precisa dos recursos e bibliotecas que o acompanham. O pacote inclui a janela Electron e o serviço Python. Para usar a aplicação distribuída, não precisas de instalar Python ou Node.js.

- **Windows x64** — extrai o ZIP e abre `OrchardAI.exe`.
- **Linux x64** — extrai o arquivo `.tar.gz` e executa `./OrchardAI` dentro da pasta extraída, numa sessão gráfica e com uma conta sem privilégios de administrador. Se o sistema recusar o arranque, confirma que permite o isolamento de processos do Chromium e tem as bibliotecas gráficas e de áudio necessárias.

Antes de atualizar, fecha o Orchard e faz uma cópia privada da pasta de dados indicada abaixo. Extrai a nova versão para uma pasta separada. Deixa a anterior intacta até confirmares que as conversas e os projetos aparecem na nova janela.

## Conversar e consultar fontes

1. Instala ou atualiza o [Ollama](https://ollama.com/download) e confirma que está a correr. Se ainda não tens um modelo local, podes obter o [Qwen3.5 4B](https://ollama.com/library/qwen3.5:4b) com `ollama pull qwen3.5:4b`. A transferência precisa de Internet e espaço adicional no disco.
2. Em **Definições → Modelos**, clica em **Atualizar modelos locais** e escolhe um modelo instalado. O Orchard contacta o Ollama em `127.0.0.1:11434` e acrescenta `:local` aos pedidos de execução. Se o serviço estiver parado, abre o Ollama ou corre `ollama serve`. Se o serviço recusar o sufixo, atualiza o Ollama.
3. Em **Biblioteca → Adicionar documentos**, escolhe uma nota ou um PDF. Experimenta «Quais são as datas importantes? Cita as fontes.» Abre a referência **D1** para verificar o excerto e a página. A pesquisa manual na biblioteca funciona mesmo sem modelo.

O raciocínio, a visão e a utilização de ferramentas dependem das capacidades do modelo. Os modelos MLX do Mac não são incluídos nos pacotes para PC. Podes guardar uma conversa como Markdown ou PDF.

## Documentos, fotografias e voz

- Cada documento pode ter até 20 MiB e 600 000 caracteres. O Orchard lê texto, código, CSV, RTF, DOCX, XLSX, PPTX, OpenDocument, EPUB, EML, IPYNB e PDF sem encriptação e com cópia permitida. Um PDF pode ter até 600 páginas, com OCR até 32 páginas digitalizadas.
- As fotografias podem ter até 80 megapíxeis e 16 384 píxeis por lado. Os formatos incluem PNG, JPEG, WebP, HEIC, HEIF, AVIF, GIF, TIFF, BMP, ICO e ICNS. Para imagens animadas, só é usado o primeiro fotograma. Uma fotografia anexada pode ser analisada por um modelo com visão. A biblioteca guarda apenas o texto reconhecido na imagem.
- Para reconhecer texto em imagens e digitalizações, instala o [Tesseract OCR](https://tesseract-ocr.github.io/tessdoc/Installation.html) e os dados de português (`por`) ou inglês (`eng`). Em Debian ou Ubuntu, os pacotes são `tesseract-ocr`, `tesseract-ocr-por` e `tesseract-ocr-eng`. No Windows usa a pasta habitual `Tesseract-OCR` em `Program Files`. Também podes colocar a instalação completa na subpasta `OCR` dos dados do Orchard, com `tesseract.exe` ou `tesseract` e a pasta `tessdata`. Confere as transcrições com o original, sobretudo números e nomes.
- O ditado em português usa o Vosk incluído. Autoriza o microfone e dita em excertos de até 27 segundos. Para ouvir as respostas, o Windows usa a síntese de voz local e dá preferência a uma voz portuguesa instalada. No Linux instala `espeak-ng`.

## Criar imagens offline

A galeria permite abrir, guardar em PNG e remover imagens. Para gerar novas imagens, instala à parte uma versão de [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/blob/master/examples/cli/README.md) com suporte para `--prompt-file` e um modelo SD 1.5 completo em formato Safetensors. Escolhe uma compilação compatível com o teu hardware e fontes em que confies.

1. Na pasta de dados do Orchard cria a subpasta `Art`. Coloca aí `sd-cli.exe` ou `sd-cli`, as bibliotecas da mesma distribuição e o modelo com o nome `model.safetensors`. No Linux confirma a permissão de execução. Usa ficheiros normais e evita ligações simbólicas.
2. Abre **Imagens → Criar imagem**. Escolhe um estilo e um formato. Com um modelo local de conversa selecionado, podes pedir a adaptação da descrição para inglês.
3. A criação pode demorar vários minutos. Podes cancelá-la. O motor e os pesos ocupam espaço adicional e o Orchard não os descarrega automaticamente.

## Projetos, terminal e Programador

Associa uma pasta local específica ao projeto. O Agente pode consultar ficheiros permitidos. Revê cada proposta de comando ou alteração antes de aprová-la. O Programador trabalha numa cópia, apresenta as verificações e pede autorização antes de gravar no projeto. A compilação dos pacotes de distribuição é um passo separado.

Experimenta `/terminal help` ou `/terminal ls`. Estes comandos locais funcionam sem dependências adicionais. As operações de gestão como `mkdir`, `cp` e `mv` podem alterar a pasta original após aprovação. Comandos com operadores e execução de código usam Bash isolado, sem rede, com uma cópia filtrada só de leitura em `/workspace` e espaço temporário descartável em `/tmp`.

- **Linux** — instala [bubblewrap](https://github.com/containers/bubblewrap) com suporte para `--unshare-user` e `--disable-userns`, Bash e as ferramentas necessárias aos testes. Se a política do sistema bloquear o bubblewrap, podes usar `ORCHARD_SANDBOX=docker ./OrchardAI` com Docker preparado.
- **Windows e Linux** — para usar [Docker](https://docs.docker.com/get-started/get-docker/) inicia o serviço local com contentores Linux. Prepara as imagens para Bash e Python com `docker pull python:3.12-slim` e para Node com `docker pull node:24-slim`. O Orchard usa apenas imagens já disponíveis localmente.

Para usar `/testar` **no código do próprio Orchard**, cria também a imagem de desenvolvimento na raiz do repositório, com Python e Docker instalados. Este passo inicial usa a rede.

```sh
python -c "print('FROM python:3.12-slim\nCOPY requirements-build.txt /tmp/\nRUN python -m pip install --only-binary=:all: -r /tmp/requirements-build.txt')" | docker build -f - -t orchard-dev-local:3.12 desktop
```

## Dados, cofre e agendamentos

A pasta de dados é `%LOCALAPPDATA%\Orchard AI` no Windows e `$XDG_DATA_HOME/orchard-ai` ou `~/.local/share/orchard-ai` no Linux. Não há sincronização automática entre computadores.

**Antes de ativar o cofre ou migrar o histórico**, fecha a aplicação e guarda uma cópia privada da pasta de dados. Por predefinição a base `Orchard.sqlite` fica sem encriptação adicional. Em **Definições → Privacidade → Cofre local**, podes protegê-la com uma palavra-passe de pelo menos 12 caracteres. A ativação admite bases até 128 MiB. Guarda a palavra-passe num local seguro. O Orchard não a recupera. Exportações, projetos, modelos e cópias de segurança ficam fora do cofre, incluindo as cópias feitas antes da ativação.

Para executar lembretes e verificações de sites ou ficheiros, mantém o computador acordado, o Orchard aberto e o cofre desbloqueado. Revê os destinos e horários antes de autorizar um agendamento. As pesquisas na Internet e as verificações de sites fazem pedidos externos. Se configurares o n8n local em `127.0.0.1:5678`, cada envio manual exige confirmação. O destino posterior dos dados depende do fluxo configurado.

Retirar um livro da biblioteca mantém os excertos já guardados nas conversas. Apagar uma conversa também remove as imagens dessa conversa da galeria. Guarda primeiro os PNG que queres conservar.

## Compilar a partir do código

Usa o sistema de destino x64, Python 3.12 num ambiente virtual limpo e Node.js 24. A janela usa Electron 45.8.2. A preparação e a compilação precisam de Internet para obter dependências e o modelo de ditado. Executa os comandos na raiz do projeto.

```sh
python -m pip install --only-binary=:all: -r desktop/requirements-build.txt
npm ci --prefix desktop --ignore-scripts
node desktop/node_modules/electron/install.js
python -m unittest discover -s desktop -v
python desktop/build.py
```

O pacote fica em `artifacts/`. Os testes de documentos e imagens usam ficheiros sintéticos e simulam o motor de geração. Para validar o computador de destino, abre o pacote, anexa uma fotografia, importa uma digitalização e confirma a página indicada na biblioteca. Se instalaste o gerador, cria uma imagem, guarda o PNG e volta a abrir a galeria. A compatibilidade com controladores gráficos, vozes, modelos e políticas de isolamento varia entre sistemas.

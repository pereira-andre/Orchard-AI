# Orchard AI 2.2.1 para Windows e Linux

Esta primeira edição para PC funciona em computadores x64. O executável abre a interface num navegador moderno no próprio computador. A pasta inclui o Python e os leitores de documentos. Os modelos ficam no Ollama e podem ser reutilizados por outras aplicações.

## Primeiro arranque

1. Extrai a pasta completa. No Windows, abre **OrchardAI.exe**. No Linux, executa `tar -xzf Orchard-AI-2.2.1-Linux-x64.tar.gz` e depois `./OrchardAI/OrchardAI`. Mantém a pasta `_internal` junto do executável.
2. Mantém a consola aberta durante a utilização. O Orchard abre o navegador predefinido. Se não existir navegador predefinido, usa a ligação privada apresentada na consola. Não a partilhes.
3. Para conversar, instala ou atualiza o [Ollama](https://ollama.com/download) e confirma que está a correr. Se ainda não tiveres um modelo local, podes obter o [Qwen3.5 4B](https://ollama.com/library/qwen3.5:4b) com `ollama pull qwen3.5:4b`. A transferência precisa de Internet e espaço adicional no disco. Se o serviço estiver parado, inicia a aplicação Ollama ou corre `ollama serve` noutro terminal.
4. Abre **Definições → Modelos** e atualiza a lista. Escolhe um modelo de conversa instalado. O Orchard procura o serviço em `127.0.0.1:11434` e pede explicitamente execução local. Se o Ollama não reconhecer o sufixo `:local`, atualiza-o.
5. Vai a **Biblioteca → Adicionar documentos**. Escolhe um PDF com texto ou uma nota. Em **Perguntar**, pede «Quais são as datas importantes? Cita as fontes.» Abre **D1** para conferir o excerto. A biblioteca também permite pesquisa manual sem modelo.

## Funcionalidades e limites

- Conversas, projetos, memórias, raciocínio quando suportado, anexos, pesquisa de mensagens, biblioteca e fontes. Guarda transcrições em Markdown ou usa a impressão do navegador para guardar em PDF.
- Lê PDF com texto selecionável e cópia permitida, texto simples, código, CSV, DOCX, XLSX, PPTX, OpenDocument, EPUB, EML e IPYNB. Limites de 20 MiB e 600 000 caracteres por ficheiro.
- Pesquisa na Internet mediante confirmação, verificação de páginas HTTPS públicas, lembretes agendados e envio manual para o n8n local. Para executar agendamentos mantém o computador acordado, o Orchard e o separador abertos. Ao sair, as tarefas ficam suspensas até reabrires a aplicação.
- Esta edição não inclui terminal, acesso direto a pastas, Agente de ficheiros, modo Programador, OCR, voz, imagens, RTF ou cofre. O texto dos documentos e o histórico são guardados numa base SQLite sem encriptação adicional do Orchard. Usa uma conta privada do sistema.
- Os executáveis são portáteis, sem assinatura comercial. A compilação é feita em Windows Server 2022 e Ubuntu 22.04, ambos x64. A compatibilidade com outras distribuições ou máquinas ARM pode variar.

## Dados e atualização

Os dados ficam em `%LOCALAPPDATA%\Orchard AI` no Windows e em `$XDG_DATA_HOME/orchard-ai` ou `~/.local/share/orchard-ai` no Linux. Não existe sincronização automática entre computadores. Os modelos MLX e o cofre do Mac usam formatos diferentes.

O serviço escuta apenas em `127.0.0.1` numa porta temporária. Usa **Sair do Orchard** ou **Ctrl+C** para terminar a sessão. Se fechares apenas o separador, o serviço termina depois de cerca de dois minutos sem contacto. Para atualizar, fecha o Orchard, guarda uma cópia privada da pasta de dados e extrai o novo pacote para uma pasta separada.

## Compilar a partir do código

Com Python 3.12 x64 num ambiente virtual limpo, executa os comandos seguintes na raiz do projeto.

```sh
python -m pip install -r desktop/requirements-build.txt
python -m unittest discover -s desktop -v
python desktop/orchard.py --self-test
python desktop/build.py
```

O pacote fica em `artifacts/`. Também podes executar manualmente o fluxo **Orchard AI para Windows e Linux** no GitHub Actions. O fluxo valida as duas plataformas e cria pacotes temporários para revisão antes de os adicionar à release. Não inclui modelos, conversas ou dados locais.

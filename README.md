# Orchard AI

Assistente pessoal com projetos, conversas e pesquisa em documentos no teu computador. [Orchard AI 2.6.0 para Mac, Windows e Linux](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.6.0)

| Sistema | Transferência | Primeiros passos |
|---|---|---|
| macOS 26 ou posterior · Apple Silicon | [ZIP para Mac](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.6.0/Orchard-AI-2.6.0-Mac-arm64.zip) | [Atualização do Mac](#atualizar-o-mac-para-a-versão-260) |
| Windows x64 | [ZIP para Windows](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.6.0/Orchard-AI-2.6.0-Windows-x64.zip) | Extrai a pasta e abre **OrchardAI.exe** |
| Linux x64 | [TAR.GZ para Linux](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.6.0/Orchard-AI-2.6.0-Linux-x64.tar.gz) | Extrai a pasta e executa `./OrchardAI/OrchardAI` |

### Agendar uma tarefa

Abre **[Agentes](Começar.md#agentes-e-agendamentos) → Descrever tarefa**. Se já tiveres agentes, escolhe primeiro **Novo agente**. Escreve «Lembra-me de rever as despesas amanhã às 09:00», escolhe **Preparar proposta** e confere o projeto e a hora antes de autorizar. Também podes acompanhar preços em euros numa página HTTPS pública, comparar excertos de texto ou receber um resumo diário ou semanal dos agentes de um projeto.

Em **Agentes → Segundo plano e notificações**, podes manter as tarefas ativas ao fechar a janela e permitir avisos genéricos do sistema. Ambas as opções vêm desligadas. O computador tem de estar acordado, o Orchard em execução e o cofre desbloqueado.

### Escolher e comparar modelos

No menu do modelo, **Automático** escolhe um Qwen3.5 original instalado para cada mensagem. Favorece rapidez em pedidos curtos e capacidade em tarefas de análise e programação, consoante a memória disponível. Clica no nome por baixo da resposta para perceberes a escolha. Para voltar à seleção manual, escolhe um modelo pelo nome.

**Desempenho e recursos** mostra a memória, o espaço livre e os tamanhos dos modelos. Se quiseres medir o desempenho, seleciona os modelos e clica em **Testar seleção**. O teste utiliza uma pergunta fixa, local e independente das tuas conversas. A escolha automática e os testes são opcionais.

### Windows e Linux

A [edição para PC](desktop/README.md) abre numa janela própria e usa os modelos locais do Ollama. No primeiro arranque, o assistente verifica o computador, sugere modelos para rapidez, equilíbrio ou qualidade e pede autorização para instalar o que falta. Partilha com o Mac a interface, a biblioteca e as referências, o cofre opcional, o Agente e o Programador. O ditado em português vem incluído. A visão depende do modelo. O OCR, a geração de imagens, alguns comandos e os testes isolados usam componentes locais opcionais. A compilação dos pacotes é feita em cada sistema. Consulta o [guia de instalação e atualização](desktop/README.md) para veres os requisitos.

### Mac

A 2.6.0 mantém o motor MLX e as preferências existentes. Em **Definições → Modelos** podes ajustar o intervalo de inatividade para libertar memória.

Assistente pessoal para Mac com texto, visão e geração de imagens local. Conversas por projeto, memória explícita, pesquisa por mensagem e edição de código numa cópia isolada.

- Na [Biblioteca](Começar.md#biblioteca-e-fontes), adiciona documentos a um projeto e pesquisa-os offline. Na conversa, clica em **D1** para abrir a passagem consultada e conferir a página do PDF.
- Em **Definições → Privacidade**, podes ativar o [cofre local](Começar.md#cofre-local). A encriptação da base é opcional e exige libsodium. Não inclui cópias anteriores nem ficheiros externos.
- **+** reúne anexos, análise e criação de imagens, pesquisa, terminal e operações em ficheiros.
- Cola uma captura com **⌘V** ou arrasta um documento. Os modelos Qwen3.5 4B e 9B originais interpretam imagens. O Apple Vision extrai texto localmente.
- Usa **Imagens** para criar, consultar e guardar PNG. O motor opcional Draw Things CLI e os pesos DreamShaper v8 ocupam cerca de 1,53 GB juntos.
- Em **…** podes fixar, arquivar e exportar conversas. **⌘K** pesquisa títulos e mensagens. **Definições → Personalização** permite gerir memórias globais e de projeto.

Mac com Apple Silicon e macOS 26 ou posterior. É necessária a instalação local de Python, MLX e modelos Qwen. Os pacotes não incluem os pesos dos modelos, as conversas ou os dados pessoais.

[Guia de utilização](Começar.md) · [Prompt editável do Programador](Resultados/Prompt-SDD-Orchard.txt) · [Todas as releases](https://github.com/pereira-andre/Orchard-AI/releases)

### Desenvolver o próprio Orchard

Escolhe **+ → Desenvolver o Orchard AI**. Se a pasta do código estiver noutro local, associa a pasta manualmente e seleciona **Programador**. As regras SDD fazem parte do Programador. Antes de editar, o modelo tem de indicar objetivo, critérios de aceitação e como verificar o resultado. O serviço exige revisão e `finish_changes` para propor alterações.

**Testar e compilar** verifica o código atual sem pedir alterações ao modelo. Para uma mudança proposta pelo modelo revê os testes e as diferenças antes de aplicar. A instalação tem uma confirmação própria. Depois de instalar a partir do Programador, fecha e reabre a app em três minutos para confirmar o arranque.

**Definições → Avançado → Recuperação do Programador** permite repor o código e a app separadamente. Se a app não abrir, fecha-a e usa `~/Library/Application Support/Orchard AI/Repor Orchard.command`, quando disponível.

## Versões disponíveis

| Release | Destaque | Pacote para Mac |
|---|---|---|
| [2.6.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.6.0) | Agentes em segundo plano, notificações, alertas de preço e resumos por projeto | [Orchard-AI-2.6.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.6.0/Orchard-AI-2.6.0-Mac-arm64.zip) |
| [2.5.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.5.0) | Escolha automática, testes de desempenho e recursos nos três sistemas | [Orchard-AI-2.5.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.5.0/Orchard-AI-2.5.0-Mac-arm64.zip) |
| [2.2.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.2.1) | Correção de arranque e edições para Windows e Linux | [Orchard-AI-2.2.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.2.1/Orchard-AI-2.2.1-Mac-arm64.zip) |
| [2.2](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.2) | Biblioteca por projeto e referências às fontes | [Orchard-AI-2.2.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.2/Orchard-AI-2.2.zip) |
| [2.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.1) | Agentes, agendamentos e cofre local | [Orchard-AI-2.1.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.1/Orchard-AI-2.1.zip) |
| [2.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.0) | Visão, imagens, documentos, memória e SDD | [Orchard-AI-2.0.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v2.0/Orchard-AI-2.0.zip) |
| [1.4](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.4) | Modo Programador | [Orchard-AI-1.4.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.4/Orchard-AI-1.4.zip) |
| [1.3](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.3) | Respostas longas | [Orchard-AI-1.3.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.3/Orchard-AI-1.3.zip) |
| [1.2](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.2) | Quatro modelos locais | [Orchard-AI-1.2.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.2/Orchard-AI-1.2.zip) |
| [1.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.1) | Raciocínio e ferramentas | [Orchard-AI-1.1.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.1/Orchard-AI-1.1.zip) |
| [1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.0) | Primeira versão local | [Orchard-AI-1.0.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.0/Orchard-AI-1.0.zip) |

## Atualizar o Mac para a versão 2.6.0

As compilações compatíveis da 1.4, 1.5, 2.0, 2.1, 2.2, 2.2.1 e 2.5.0 podem passar diretamente à 2.6.0. Guarda uma cópia segura dos teus dados e fecha o Orchard com **⌘Q**.

Na [release 2.6.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v2.6.0), descarrega o ZIP **Mac-arm64**, o instalador **.command** e **SHA256SUMS.txt** para a mesma pasta. Verifica as duas somas correspondentes com `grep -E 'Mac-arm64|[.]command$' SHA256SUMS.txt | shasum -a 256 -c -`. Abre `Instalar-Orchard-AI-2.6.0.command` e escreve `INSTALAR` para confirmar. O instalador guarda a aplicação anterior. Os documentos entram na biblioteca só quando os selecionas.

## Recuperar uma versão

**Antes de abrir uma versão sem suporte para o cofre, desativa a encriptação na 2.6.0.** Pausa os agentes antes de recuar. A 2.5.0 apresenta os resumos e as tarefas com preço, excertos ou lembrete adicional como lembretes locais. Evita editá-los nessa versão para conservar as regras da 2.6.0.

1. Fecha o Orchard AI com **⌘Q**. Guarda uma cópia da app atual e da pasta `~/Library/Application Support/Orchard AI` antes de abrir uma versão antiga. As versões partilham a base de dados local.
2. Escolhe uma versão em [Releases](https://github.com/pereira-andre/Orchard-AI/releases) e descarrega **Orchard-AI-2.0.zip** e **SHA256SUMS.txt**. Os ficheiros “Source code” contêm o código do projeto. Para usar a aplicação, escolhe o ZIP com o nome Orchard-AI.
3. Para verificar o pacote, executa `shasum -a 256 Orchard-AI-2.0.zip` na pasta da transferência e compara o valor do ZIP escolhido com a linha correspondente em SHA256SUMS.txt.
4. Descomprime o ZIP. Guarda a versão atual fora de `~/Applications` e copia **Orchard AI.app** para essa pasta. Abre a app e confirma o modelo, uma conversa e a função que precisas. Se houver problemas, fecha-a e repõe a cópia anterior.

As aplicações têm assinatura local. Se o macOS impedir a abertura de um pacote descarregado, usa a cópia local de confiança ou recompila o código da versão pretendida. A reposição da app mantém o código do projeto inalterado.

## Código desta versão

A versão 2.6.0 mantém o histórico e reutiliza os modelos já instalados. A pesquisa de documentos usa um índice local de palavras e dispensa modelos adicionais. As novas tabelas são criadas ao abrir o serviço. O gerador opcional é instalado em separado, conforme o [guia de imagens](Começar.md#imagens).

Com as ferramentas de compilação do Xcode instaladas, executa `./build.sh` na raiz do projeto. A aplicação compilada fica em `build/Orchard AI.app`.

## Manter o histórico

O arquivo local de releases deste Mac fica em `Resultados/Releases/`. As pastas de compilação, os ZIPs e os registos de execução ficam fora do controlo de versões.

Para publicar uma fase nova, confirma primeiro a versão e o número da compilação em `Info.plist`. Testa a aplicação, revê as alterações, cria um commit e uma etiqueta nova. Publica o ZIP da app e as somas de verificação numa release com a mesma etiqueta. Preserva as etiquetas anteriores para permitir a recuperação.

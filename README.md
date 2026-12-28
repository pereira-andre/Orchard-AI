# Orchard AI

Assistente pessoal com projetos, conversas e pesquisa em documentos no teu computador. [Orchard AI 3.3.0 para Mac, Windows e Linux](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.3.0)

| Sistema | Transferência | Primeiros passos |
|---|---|---|
| macOS 26 ou posterior · Apple Silicon | [ZIP para Mac](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.3.0/Orchard-AI-3.3.0-Mac-arm64.zip) | [Atualização do Mac](#atualizar-o-mac-para-a-versão-310) |
| Windows x64 | [ZIP para Windows](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.3.0/Orchard-AI-3.3.0-Windows-x64.zip) | Extrai a pasta e abre **OrchardAI.exe** |
| Linux x64 | [TAR.GZ para Linux](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.3.0/Orchard-AI-3.3.0-Linux-x64.tar.gz) | Extrai a pasta e executa `./OrchardAI/OrchardAI` |

## Preparar o modelo mais cedo

Em **Definições → Modelos**, ativa **Preparar o modelo ao abrir** e guarda. É opcional e vem desligado. O Orchard tenta carregar em memória o modelo local escolhido agora, ao abrir a aplicação e depois de desbloquear o cofre. Em modo automático prepara o último modelo manual. Cada pedido mantém a escolha automática habitual. A preparação não transfere modelos, não cria conversas nem envia mensagens.

Se a memória disponível for insuficiente, o carregamento fica para o pedido. Podes definir um intervalo de 1, 5, 10 ou 15 minutos de inatividade ou escolher **Libertar memória**. No Ollama, o tempo de retenção é um pedido ao serviço local. O estado e o consumo efetivo dependem também de outras aplicações que o utilizem.

## Conversas e modos

Usa as setas no menu **Conversa**, **Agente** e **Programador**. Enter seleciona e Esc fecha. As sugestões de modo são opcionais. A pasta só é usada depois de escolheres o modo. Ao retomar uma conversa, confirma a mudança de modo se quiseres repetir o pedido com as ferramentas originais. Cancelar mantém a resposta anterior.

O Programador mostra as diferenças e as verificações antes da análise detalhada. Em conversas longas o Orchard reutiliza as mensagens já apresentadas. A barra lateral reúne os agendamentos em **Automatizações**. Os fluxos de ficheiros e pesquisas ficam em **Ferramentas → Regras do projeto**.

## Gerir modelos

Abre o seletor de modelos no canto superior direito e escolhe **[Gerir modelos](Guia-Modelos.md)**. Pesquisa nos modelos instalados, fixa favoritos, oculta entradas do menu rápido e escolhe **Usar** para mudar de modelo.

Em **Catálogo**, pesquisa por utilização ou escreve uma etiqueta do Ollama, por exemplo `gemma3:1b`. Revê a origem, o tamanho estimado e a confirmação antes de transferir. A remoção no Ollama afeta as outras aplicações que partilham esse motor. Os modelos adicionais são de escolha manual.

No Mac podes também adicionar pastas de modelos MLX compatíveis para conversar por texto. O Ollama é opcional. A atualização mantém os modelos existentes e não transfere novos pesos.

### Funcionalidades da 3.0.1 mantidas

- O Orchard mantém o mesmo critério de extensão da resposta em todos os temas. Cada modelo conserva o seu comportamento e os seus limites de contexto.
- Se o raciocínio inicial demorar demasiado, o Orchard passa à resposta direta. O MLX continua no mesmo fluxo. No Ollama há uma única nova tentativa antes de ser apresentada qualquer resposta.
- Em Windows e Linux o Ollama reutiliza o modelo entre pedidos próximos. O Programador avalia uma operação de cada vez e mantém a revisão antes de gravar.

## Explorar a versão 3.3.0

Abre **Ferramentas** na barra lateral ou em **+** junto à mensagem. Confere o projeto selecionado antes de trabalhar com os seus ficheiros. A conversa local continua disponível offline com um modelo instalado.

| Quero… | Onde começar |
|---|---|
| Transformar uma resposta num documento ou organizar uma pasta | [Área de trabalho e automatizações](Guia-Ferramentas.md) para editar e exportar texto, procurar duplicados ou extrair valores de faturas. |
| Explorar outra resposta sem perder a original | [Conversas e equipa](Guia-Conversas.md) para criar ramos, guardar favoritos ou pedir uma análise em quatro etapas ao modelo local. |
| Fazer uma pergunta noutra aplicação | [Voz e atalhos](Guia-Acessos.md) para abrir o acesso rápido, recortar o ecrã, conversar por voz ou transcrever uma gravação. |
| Rever acessos e alterações | [Atividade e permissões](Guia-Ferramentas.md) para consultar ações do projeto e desfazer operações compatíveis. O [Guardian](Guia-Conversas.md#guardian) observa mudanças no computador se o ativares nessa sessão. |
| Consultar um projeto pelo telemóvel | [Orchard Remote](Guia-Ferramentas.md) para autorizar uma sessão HTTPS temporária numa rede privada e escolher o que partilhar. |
| Mudar de computador ou atualizar a app | [Manutenção](Guia-Manutencao.md) para criar e restaurar cópias encriptadas, consultar o espaço ocupado, diagnosticar problemas e procurar versões no GitHub privado. |

### Agendar uma tarefa

Abre **[Automatizações](Começar.md#automatizações-e-agendamentos) → Descrever tarefa**. Se já tiveres automatizações, escolhe primeiro **Nova automatização**. Escreve «Lembra-me de rever as despesas amanhã às 09:00», escolhe **Preparar proposta** e confere o projeto e a hora antes de autorizar. Também podes acompanhar preços em euros numa página HTTPS pública, comparar excertos de texto ou receber um resumo diário ou semanal das automatizações de um projeto.

Em **Automatizações → Segundo plano e notificações**, podes manter as tarefas ativas ao fechar a janela e permitir avisos genéricos do sistema. Ambas as opções vêm desligadas. O computador tem de estar acordado, o Orchard em execução e o cofre desbloqueado.

### Escolher e comparar modelos

No menu do modelo, **Automático** escolhe um Qwen3.5 original instalado para cada mensagem. Favorece rapidez em pedidos curtos e capacidade em tarefas de análise e programação, consoante a memória disponível. Clica no nome por baixo da resposta para perceberes a escolha. Para voltar à seleção manual, escolhe um modelo pelo nome.

**Desempenho e recursos** mostra a memória, o espaço livre e os tamanhos dos modelos. Se quiseres medir o desempenho, seleciona os modelos e clica em **Testar seleção**. O teste utiliza uma pergunta fixa, local e independente das tuas conversas. A escolha automática e os testes são opcionais.

### Windows e Linux

A [edição para PC](desktop/README.md) abre numa janela própria e usa os modelos locais do Ollama. No primeiro arranque, o assistente verifica o computador, sugere modelos para rapidez, equilíbrio ou qualidade e pede autorização para instalar o que falta. Partilha com o Mac a interface, a biblioteca e as referências, o cofre opcional, o Agente e o Programador. O ditado em português vem incluído. A visão depende do modelo. O OCR, a geração de imagens, alguns comandos e os testes isolados usam componentes locais opcionais. A compilação dos pacotes é feita em cada sistema. Consulta o [guia de instalação e atualização](desktop/README.md) para veres os requisitos.

### Mac

A 3.3.0 mantém o motor MLX e as preferências existentes. Em **Definições → Modelos** podes ajustar o intervalo de inatividade para libertar memória.

- Na [Biblioteca](Começar.md#biblioteca-e-fontes), adiciona documentos a um projeto e pesquisa-os offline. Na conversa, clica em **D1** para abrir a passagem consultada e conferir a página do PDF.
- Em **Definições → Privacidade**, podes ativar o [cofre local](Começar.md#cofre-local). A encriptação da base é opcional. Tanto o cofre como as cópias encriptadas de Manutenção exigem libsodium. Não inclui cópias anteriores nem ficheiros externos.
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
| [3.3.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.3.0) | Pré-carregamento opcional e gestão de memória | [Orchard-AI-3.3.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.3.0/Orchard-AI-3.3.0-Mac-arm64.zip) |
| [3.2.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.2.0) | Continuidade, modos e conversas longas | [Orchard-AI-3.2.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.2.0/Orchard-AI-3.2.0-Mac-arm64.zip) |
| [3.1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.1.0) | Gestor de modelos MLX e Ollama, catálogo, pesquisa e favoritos | [Orchard-AI-3.1.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.1.0/Orchard-AI-3.1.0-Mac-arm64.zip) |
| [3.0.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.0.1) | Respostas, raciocínio e operações do Programador | [Orchard-AI-3.0.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.0.1/Orchard-AI-3.0.1-Mac-arm64.zip) |
| [3.0.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.0.0) | Documentos, automatizações, equipa local, voz, acesso pelo telemóvel e cópias encriptadas | [Orchard-AI-3.0.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.0.0/Orchard-AI-3.0.0-Mac-arm64.zip) |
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

## Atualizar o Mac para a versão 3.3.0

As compilações compatíveis da 1.4, 1.5, 2.0, 2.1, 2.2, 2.2.1, 2.5.0, 2.6.0, 3.0.0, 3.0.1, 3.1.0 e 3.2.0 podem passar diretamente à 3.3.0. Fecha o Orchard com **⌘Q** e guarda uma cópia privada de `~/Library/Application Support/Orchard AI`.

Na [release 3.3.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.3.0), descarrega o ZIP **Mac-arm64**, o instalador **.command** e **SHA256SUMS.txt** para a mesma pasta. Verifica as duas somas correspondentes com `grep -E 'Mac-arm64|[.]command$' SHA256SUMS.txt | shasum -a 256 -c -`. Abre `Instalar-Orchard-AI-3.3.0.command` e escreve `INSTALAR` para confirmar. O instalador guarda a aplicação anterior. Confirma a versão e abre uma conversa anterior.

Para as versões seguintes, usa [Ferramentas → Manutenção → Atualizações](Guia-Manutencao.md#atualizar-pelo-github). A consulta integrada usa a GitHub CLI ou um token de leitura. A procura automática é opcional e a instalação exige confirmação.

## Recuperar uma versão

**Antes de abrir uma versão sem suporte para o cofre, desativa a encriptação na 3.3.0.** Pausa os agentes e as automatizações antes de recuar. A 2.5.0 apresenta os resumos e as tarefas com preço, excertos ou lembrete adicional como lembretes locais. Evita editá-los nessa versão para conservar as regras da 2.6.0.

1. Fecha o Orchard AI com **⌘Q**. Guarda uma cópia da app atual e da pasta `~/Library/Application Support/Orchard AI` antes de abrir uma versão antiga. As versões partilham a base de dados local.
2. Escolhe uma versão em [Releases](https://github.com/pereira-andre/Orchard-AI/releases) e descarrega o ZIP para Mac dessa versão e **SHA256SUMS.txt**. Os ficheiros “Source code” contêm o código do projeto. Para usar a aplicação, escolhe o ZIP com o nome Orchard-AI.
3. Para verificar o pacote da 2.6.0, por exemplo, executa `shasum -a 256 Orchard-AI-2.6.0-Mac-arm64.zip` na pasta da transferência e compara o valor do ZIP escolhido com a linha correspondente em SHA256SUMS.txt.
4. Descomprime o ZIP. Guarda a versão atual fora de `~/Applications` e copia **Orchard AI.app** para essa pasta. Abre a app e confirma o modelo, uma conversa e a função que precisas. Se houver problemas, fecha-a e repõe a cópia anterior.

As aplicações têm assinatura local. Se o macOS impedir a abertura de um pacote descarregado, usa a cópia local de confiança ou recompila o código da versão pretendida. A reposição da app mantém o código do projeto inalterado.

## Código desta versão

A versão 3.3.0 mantém o histórico e reutiliza os modelos já instalados. A pesquisa de documentos usa um índice local de palavras e dispensa modelos adicionais. As novas tabelas são criadas ao abrir o serviço. O gerador opcional é instalado em separado, conforme o [guia de imagens](Começar.md#imagens).

Com as ferramentas de compilação do Xcode instaladas, executa `./build.sh` na raiz do projeto. A aplicação compilada fica em `build/Orchard AI.app`.

## Manter o histórico

O arquivo local de releases deste Mac fica em `Resultados/Releases/`. As pastas de compilação, os ZIPs e os registos de execução ficam fora do controlo de versões.

Para publicar uma fase nova, confirma primeiro a versão e o número da compilação em `Info.plist`. Testa a aplicação, revê as alterações, cria um commit e uma etiqueta nova. Publica os pacotes dos três sistemas, o instalador do Mac e as somas de verificação numa release com a mesma etiqueta. Preserva as etiquetas anteriores para permitir a recuperação.

## Direitos de autor

© 2026 André Pereira. Todos os direitos reservados. Orchard Works é a designação do projeto. Consulte o [aviso de direitos de autor](LICENSE.txt). As dependências, bibliotecas e modelos de terceiros mantêm as licenças dos respetivos titulares.

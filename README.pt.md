# Orchard AI

**Português** · [English](README.md) | [Versão 4.1.0 · compilação 27](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.1.0) | [Guia da Mesa](Guia-Mesa.md)

O Orchard é um assistente local para Mac, Windows e Linux. Organiza conversas e documentos por projeto, mostra as passagens usadas nas respostas e ajuda-te a rever alterações ao código antes de as aplicares. Com um modelo instalado, podes conversar e consultar documentos sem Internet.

Na **Mesa de agentes**, podes [criar uma equipa reutilizável](#criar-uma-equipa-na-mesa), [transformar uma lista num PDF](#relatórios-e-avisos-na-mesa) ou [partilhar um circuito em JSON](#onde-ficam-os-circuitos). No Mac, também podes ligar o **LocalMaxxer** como motor de texto opcional.

| Sistema | Transferência | Primeiros passos |
|---|---|---|
| macOS 26 ou posterior · Apple Silicon | [ZIP para Mac](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Mac-arm64.zip) | [Requisitos do Mac](#mac) · [Atualizar uma instalação existente](#atualizar-o-mac-para-a-versão-410) |
| Windows x64 | [ZIP para Windows](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Windows-x64.zip) | Extrai a pasta completa e abre `OrchardAI.exe`. |
| Linux x64 | [TAR.GZ para Linux](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Linux-x64.tar.gz) | Extrai a pasta completa e executa `./OrchardAI/OrchardAI`. |

Os modelos de conversa e de geração de imagens são transferidos à parte. Os pacotes não incluem conversas nem dados pessoais. No Mac, precisas do ambiente Python e MLX do Orchard. Em [Windows e Linux](#windows-e-linux), o assistente de configuração pede autorização para instalar o que falta.

O Orchard usa português quando o sistema está em português e inglês nos restantes casos. Para escolheres o idioma, abre **Definições → Geral → Idioma / Language** ou **Settings → General → Language / Idioma**. Escolhe **Português (Portugal)**, **English** ou **Idioma do sistema** e guarda. Termina a tarefa em curso e guarda os rascunhos antes de mudar de idioma. A janela volta a abrir com os mesmos projetos e conversas.

## Novidades da Mesa de agentes na versão 4.1

Queres perceber por que motivo um aviso de atraso só aparece em algumas entregas? Abre **Testar → Diagnóstico e previsão**. Seleciona a condição para seguir os dois ramos, ver quantas vezes o circuito pode chamar o modelo e localizar blocos incompletos. [Vê como se calcula a previsão](Guia-Mesa.md#ver-dependências-e-prever-uma-execução).

![A condição sobre atrasos encaminha os pedidos para um aviso ou para a fila normal](docs/images/mesa-inspect.png)

- Em **[Modelos](Guia-Mesa.md#reutilizar-um-circuito-da-biblioteca)**, pesquisa exemplos e desenhos do projeto, revê as ligações e abre uma cópia sem conceder acessos.
- O **[Copiloto](Guia-Mesa.md#rever-um-circuito-com-o-copiloto)** pode sugerir onde pedir aprovação humana. Revê a alteração, aplica-a ao desenho e desfaz se precisares.
- As **leituras em paralelo** permitem ler até três sites, ficheiros ou imagens independentes ao mesmo tempo em circuitos compatíveis. Revê os acessos antes de executar. Os agentes e as entregas continuam a correr em sequência.
- O **[Histórico de execuções](Guia-Mesa.md#rever-uma-execução-sem-repetir-as-ações)** mostra o ramo escolhido e a duração de cada passo. A reprodução usa registos locais sem chamar o modelo nem enviar outro aviso.

![Reprodução de um pedido que seguiu pelo ramo Não](docs/images/mesa-history.png)

## Edição e recuperação de horários

Um comando por enviar fica fora de **Retomar sessão**, mesmo ao reabrir uma conversa do Programador. Se começar uma execução agendada durante a edição de um agente, mantém a ficha aberta e retoma a edição depois. Volta a rever qualquer autorização interrompida. Uma referência local distingue perfis com o mesmo nome.

- **Verificar** segue as ligações das imagens antes de executar. Em **Equipa**, abre o perfil indicado e revê a opção Visão.
- Uma pausa automática cria um aviso na Caixa do projeto. O horário conserva a frequência anterior e fica em pausa até voltares a aprovar. O Centro de controlo separa o estado atual do resultado anterior.
- Em **Gerir modelos**, procura os Qwen originais por Visão, Ferramentas ou Raciocínio.

## Criar uma equipa na Mesa

Para uma revisão semanal, a Marta pode reunir informação dos documentos do projeto, o Duarte conferir os números e a Sofia verificar se o resultado cumpre os critérios. Cada perfil tem instruções, modelo, projetos autorizados e limites próprios.

![Equipa com Marta, Duarte e Sofia e respetivos modelos locais](docs/images/mesa-team.png)

1. Abre um projeto e escolhe **Mesa de agentes → Equipa**. Começa com uma sugestão ou cria um perfil de raiz. Ativa a biblioteca, a visão ou a memória apenas onde forem necessárias. Revê as opções antes de guardar.
2. Escolhe **Criar circuito**, seleciona os agentes por ordem e escreve o pedido inicial. Podes usar o último agente como supervisor ou arrastar a inicial de um agente para um circuito que já tenhas.
3. Abre o desenho na Mesa, verifica as ligações e guarda. **Testar → Simular com amostras** usa os dados de exemplo. **Executar** pede que revejas os acessos antes de usar os modelos locais.

![Sequência de trabalho da Marta para o Duarte e depois para a Sofia](docs/images/mesa-handoff.png)

Os agentes trabalham um de cada vez. Cada agente recebe a saída do bloco anterior. Com a memória ativa, pode também usar os últimos 2 000 caracteres do seu resultado anterior neste projeto. Uma interrupção ou recusa mantém a memória anterior. [Acessos, memória e limites](Guia-Mesa.md#criar-uma-equipa-reutilizável).

### Acompanhar uma execução e atualizar um subcircuito

Abre **Inspecionar** para ver o que passou num cabo. Nos circuitos maiores, usa o mapa para navegar, procura um bloco com **/** e fixa o painel de resultados quando o quiseres ao lado do desenho.

![Inspeção dos dados entre a formatação do percurso e a lista de expedição](docs/images/mesa-overview.png)

Um agente ligado usa o perfil atual. O subcircuito mantém uma cópia do desenho guardado. Seleciona o subcircuito e escolhe **Comparar versões** para rever as diferenças antes de atualizar a cópia. Quando a tarefa ou os acessos mudam, o agendamento exige nova autorização.

![Revisão das alterações antes de atualizar um subcircuito](docs/images/mesa-update.png)

## Relatórios e avisos na Mesa

A Mesa tem 27 tipos de bloco. Experimenta estes dois exemplos sem modelo nem Internet.

1. Num projeto novo, abre **Mesa de agentes → Exemplos → Relatório de entregas**. **Extrair** lê as paragens no JSON da encomenda. **Repetir** numera-as. Abre **Cabos** para ver que ligações transportam JSON ou ficheiros.
2. Escolhe **Testar → Simular com amostras**. Confirma que a lista começa em Lisboa, passa por Coimbra e termina no Porto. A simulação deixa a caixa do projeto intacta.
3. Clica em **Executar** e revê o pedido para criar um PDF. Quando a execução terminar com sucesso, abre **Caixa → Guia de entrega.pdf → Guardar como…** e escolhe o destino. O bloco **Documento** também cria ficheiros Markdown e Excel.

![Relatório de entregas na Mesa com a legenda dos cabos aberta e cinco blocos ligados](docs/images/mesa-data.png)

Abre **Exemplos → Detetar alterações**. Executa duas vezes com «Em trânsito», muda o **Estado** para «Entregue» e volta a executar. **Comparar** guarda o valor anterior. Só a alteração aciona a **Notificação**. Abre **Dados** para consultar ou apagar o valor guardado.

| Rever um documento antes de guardar uma cópia | Seguir o ramo que enviou o aviso |
| --- | --- |
| ![Pré-visualização de Guia de entrega.pdf na caixa do projeto](docs/images/mesa-inbox.png) | ![Detetar alterações envia um aviso quando o estado muda para Entregue](docs/images/mesa-changes.png) |

Uma **Variável** permite reutilizar um valor durante a execução. **Memória** e **Base de dados** conservam valores entre execuções bem-sucedidas no mesmo projeto. **Espera** permite aguardar um intervalo, um sinal manual ou o próximo aviso das automatizações do projeto. Um [Subcircuito](Guia-Mesa.md#reutilizar-um-circuito-guardado) incorpora uma cópia de um desenho guardado. Usa **Trocar circuito** para incluir alterações posteriores.

## Montar um circuito na Mesa

Em **Simples**, escolhe uma entrada. Ao escolheres o passo seguinte, o Orchard liga-o ao bloco selecionado. **Avançado** mostra todos os blocos. Larga um cabo no vazio para ver opções compatíveis, usa **+** num cabo para inserir um passo ou procura com **Ctrl K** (**⌘ K** no Mac). Com Shift, clica em vários blocos para os agrupar ou duplicar. O alfinete cria uma nota e o minimapa ajuda a navegar em desenhos maiores.

Experimenta **Exemplos → Triagem de pedidos** com «Não é urgente. Entregar na segunda-feira.» A regra **Sem negação direta** reconhece negações em português e inglês e envia este pedido para a fila normal. As regras **Contém** existentes mantêm o significado literal. Para testar um limite, liga **Número** ou uma contagem de palavras a **Condição**. Para testar os dois ramos, liga **Decisão**, define **Texto igual a** como `true` e alterna entre verdadeiro e falso.

A **gravação automática** é opcional. Quando ativa, guarda um rascunho de recuperação por projeto neste computador. Mudar posições, nomes, notas ou grupos conserva o horário e o último resultado. Uma alteração a uma entrada, operação ou ligação exige nova revisão. Uma recusa do Supervisor interrompe essa execução sem contar como falha técnica.

![Triagem de pedidos encaminha «Não é urgente» para a fila normal](docs/images/mesa-editor.png)

## Testar um circuito antes de o executar

1. Abre **Mesa de agentes → Testar → Verificar blocos** para localizar entradas em falta, ligações inválidas, ficheiros e modelos. Escolhe **Simular com amostras** para seguir o percurso offline com dados de exemplo. A simulação ignora as esperas e usa dados temporários. Mantém intactos os ficheiros, os registos do projeto, a caixa e as permissões. Dispensa modelos e ligações a sites.
2. **Executar passo a passo** inicia uma execução real. Revê cada entrada e decide se queres continuar. Acrescenta **Aprovação** para exigir uma decisão tua mesmo numa execução normal. Sem confirmação, a execução para ao fim de cinco minutos. Um circuito com este bloco não pode ser agendado.
3. O **Supervisor** pede a um modelo local que avalie o texto segundo os teus critérios. Se o aceitar, passa a entrada original. O modelo pode enganar-se. Usa **Aprovação** para decisões que queiras tomar pessoalmente.
4. **Testar → Execuções desta sessão** mantém excertos de até cinco execuções manuais até limpares a lista ou fechares a Mesa. Quando **Repetir a partir da falha** estiver disponível, tens 15 minutos para corrigir o bloco e tentar de novo. O Orchard pode reutilizar leituras e respostas de agentes. Repete as revisões e pede de novo os acessos. Inicia uma nova execução para circuitos com **Memória**, **Comparar**, **Base de dados**, **Espera**, **Imagem**, **Biblioteca**, **Notificação**, **Documento** ou **Subcircuito**.

Abre o menu **Mesa de agentes** para aceder a **Modelos de circuito** e **Versões anteriores**. Os modelos são cópias independentes no projeto. Cada circuito mantém até 12 desenhos anteriores. Ao abrir uma versão, recebes um rascunho. Guardar alterações ao funcionamento pausa o agendamento. Estes registos incluem textos e definições dos blocos. Podes apagar modelos e limpar versões separadamente. Ao partilhar em JSON, só vai o desenho selecionado.

![A aprovação pausa o circuito para reveres a entrada antes de continuar](docs/images/mesa-approval.png)

Experimenta o [exemplo de aprovação offline](docs/examples/approval.json). Descarrega o JSON original e abre **Mesa de agentes → Importar JSON**. Executa o rascunho e aprova a data para veres **ENTREGA NA SEXTA-FEIRA**.

## Centro de controlo

Abre **Automatizações → Centro de controlo** para ver agentes, lembretes, regras e circuitos. Filtra por projeto ou escolhe tarefas em curso, agendadas ou com erro. Seleciona uma tarefa para ver os acessos e a atividade recente. Podes interromper uma execução, pausar o agendamento ou rever a próxima ação antes de a autorizar. Para os circuitos, o Orchard abre o desenho correspondente na Mesa.

- **Histórico** mostra a atividade recente e os erros. Os circuitos agendados conservam o último resultado e o estado e a hora de até dez execuções.
- **Permissões** reúne agendamentos ativos, monitorização local e acesso remoto. **Pausar todos os projetos** abrange todos os projetos mesmo com um filtro ativo. A monitorização e o acesso remoto têm botões próprios para os interromper.
- **Recursos** mostra memória disponível, espaço livre, modelos selecionado e carregado, CPU e pico de memória do serviço Orchard. Os motores dos modelos podem consumir recursos adicionais.

![Centro de controlo com um lembrete e dois circuitos](docs/images/control-center.png)

## Fiabilidade e recuperação de rascunhos

- **Automatizações → Pausar todas** interrompe os agentes e pausa os horários de todos os projetos, incluindo a Mesa e as regras do projeto. As conversas normais, a monitorização do computador e as cópias de segurança têm controlos próprios. Antecipar um lembrete por intervalo mantém a próxima hora prevista.
- **Retomar sessão** é opcional. Quando ativado, também recupera os rascunhos locais da Área de trabalho por projeto. Guarda ou descarta alterações pendentes antes de mudar de idioma. Guarda as propostas de IA e os circuitos duplicados antes de sair da Mesa.
- Numa pesquisa direta ou pedido de terminal, os anexos ficam na caixa de mensagem. Se o resumo não tiver citações válidas, o Orchard tenta de novo com os mesmos excertos locais. Se continuar sem conseguir validar a síntese, mostra um excerto identificado.
- A Mesa verifica modelos e ficheiros necessários antes da execução. Na extração de campos simples, pode comparar valores literais com a entrada. Revê os resultados de tarefas abertas antes de os usar.

## Mesa de agentes

![Circuito da Mesa em que a Inês e o Luís analisam o mesmo pedido e o bloco Combinar reúne as duas respostas](docs/images/mesa.png)

1. Escolhe o projeto e abre **Mesa de agentes → Exemplos → Revisão por dois agentes**.
2. Em **Pedido**, substitui o exemplo por «A Leonor envia o orçamento na segunda-feira.» Seleciona **Inês → Testar até aqui** e vê se o modelo identificou a Leonor.
3. Escolhe **Executar** para incluir o Luís, que procura o dia. Em **Execução**, abre cada passo e compara as entradas com as saídas. Se o painel estiver fechado, escolhe **Ver passos**. Podes usar **Parar** para interromper o circuito.
4. Dá um nome ao circuito e escolhe **Guardar**. O ponto laranja indica alterações por guardar.

Para criares outro circuito, arrasta blocos para a grelha e liga cada saída à entrada seguinte. **Criar com IA** gera uma proposta que podes rever antes de a executar. Cada desenho admite até 32 blocos e 64 ligações, sem ciclos. Podes usar até três níveis de subcircuitos, com 128 blocos no total. Os agentes trabalham um de cada vez.

**Queres experimentar sem modelo?** Em **Exemplos → Triagem de pedidos**, executa o exemplo com a palavra «urgente». Retira essa palavra e volta a executar. O bloco **Condição** encaminha a mensagem para a outra saída.

![Circuito de triagem com a condição «É urgente?», os dois caminhos possíveis e o resultado da execução](docs/images/mesa-condition.png)

### Onde ficam os circuitos?

**O desenho é JSON e faz parte da base de dados local do Orchard.** Ao escolheres **Guardar**, o Orchard associa o circuito ao projeto atual. No menu **Mesa de agentes**, no canto superior esquerdo, podes voltar a abri-lo, duplicá-lo ou apagá-lo. Usa **Duplicar** e guarda a cópia com outro nome para conservares o original.

Na base SQLite `Orchard.sqlite`, o campo `orchard_circuits.spec` guarda a versão do formato (`version`), os blocos com as suas posições e configurações (`graph.nodes`), as ligações (`graph.edges`) e os grupos e notas opcionais. O nome, a revisão, o agendamento, os acessos autorizados e o último resultado agendado ficam em campos separados.

**Para partilhar um circuito**, abre **Mesa de agentes → Exportar JSON**. O Orchard escolhe a versão mais antiga compatível do [formato `orchard-mesa`](Guia-Mesa.md#partilhar-um-circuito-em-json), da v1 à v5. As ligações a perfis usam a v5. A importação e o restauro portátil deixam as ligações por atribuir. Volta a escolher perfis locais, inclusive em **Ligações à equipa** nos subcircuitos. O desenho exportado exclui as instruções do perfil, permissões e memória individual. O desenho fica em texto simples, mesmo com o cofre ativo. Antes de partilhar, revê textos, instruções, caminhos relativos, endereços, nomes de modelos e subcircuitos incorporados. As autorizações, os horários, os resultados, as entregas na caixa e os valores guardados no projeto ficam de fora.

**Importar JSON** permite rever o circuito e abre uma cópia por guardar. A importação não executa nem agenda tarefas. Os ficheiros do n8n usam outro formato.

O [cofre opcional](Começar.md#cofre-local) protege a base. As [cópias encriptadas](Guia-Manutencao.md) permitem mudar de computador. O restauro recupera os desenhos dos circuitos e deixa de fora os registos de **Dados** e as entregas da **Caixa**. Guarda documentos importantes à parte. Volta a associar as pastas necessárias e a autorizar os agendamentos. Consulta o [guia de gestão dos circuitos](Guia-Mesa.md#guardar-e-gerir-circuitos).

### Acessos e horários

**Ficheiro** lê um excerto de texto. Liga **Imagem** diretamente a um **Agente** com visão para analisar um PNG ou JPEG da pasta do projeto. **Biblioteca** pesquisa os documentos ativos do projeto e cita as fontes. **Site** consulta uma página HTTPS pública e requer Internet. Antes de autorizar, revê as origens, os dados guardados e as entregas de todo o circuito, incluindo os subcircuitos. **Código** permite expressões limitadas para tratar texto e não executa comandos de terminal.

Para repetir um circuito, guarda-o, clica no relógio junto a **Guardar** e revê os acessos antes de autorizar o intervalo de 1, 6 ou 24 horas. O computador tem de estar acordado, o Orchard em execução e o cofre desbloqueado. O relógio mostra o último resultado agendado. Guardar uma alteração ao funcionamento pausa o agendamento e limpa esse resultado. Os circuitos com **Aprovação** ou um sinal manual exigem execução manual. Para configurar avisos de preço ou de texto, consulta [Automatizações](#agendar-uma-tarefa).

## LocalMaxxer opcional no Mac

O Orchard pode usar o [LocalMaxxer 0.3.0 para Apple Silicon](https://github.com/LocalMaxxer/LocalMaxxer/releases/tag/v0.3.0) em **Conversa** e nos blocos **Agente** da Mesa. A integração aceita apenas texto. Para visão, ferramentas, modo **Agente** ou **Programador**, escolhe outro modelo compatível. O MLX e o Ollama funcionam sem o LocalMaxxer.

1. Em **Gerir modelos → LocalMaxxer**, confere os requisitos de memória e disco. A aplicação LocalMaxxer e os modelos são instalados em separado.
2. Coloca o LocalMaxxer em Aplicações, transfere o modelo no próprio LocalMaxxer e fecha-o para libertar memória.
3. Atualiza a lista no Orchard. Em **Rever acesso**, confirma o motor e a pasta de modelos. Escolhe **Instalados → Usar** ou seleciona o modelo num bloco **Agente**.

![Painel LocalMaxxer no gestor de modelos do Orchard com requisitos de memória e espaço por modelo](docs/images/localmaxxer.png)

O motor externo recebe o pedido e o contexto de texto aplicável, que pode incluir excertos da biblioteca e dos anexos. Podes revogar o acesso em **Desativar** sem apagar os modelos. Consulta o [guia do LocalMaxxer](Guia-Mesa.md#localmaxxer-opcional-no-mac) para rever as permissões e os limites.

O **LFM2.5 8B-A1B Q4_K_M** (cerca de 5,2 GB) foi testado num Mac M1 com 16 GB de memória. Pode inventar dados ao extrair nomes ou datas. Confere a resposta com o original. O catálogo reconhece quatro variantes do **Qwen 4 35B-A3B**, mas nenhuma foi carregada no teste. Esta integração não inclui DeepSeek nem os pesos auxiliares Turbo.

## Conversas e modos

![Ecrã inicial do Orchard com a barra lateral de projetos, o seletor de modelos e a caixa de mensagem](docs/images/chat.png)

Usa as setas no menu **Conversa**, **Agente** e **Programador**. Enter seleciona e Esc fecha. As sugestões de modo são opcionais. A pasta só é usada depois de escolheres o modo. Ao retomar uma conversa, confirma a mudança de modo se quiseres repetir o pedido com as ferramentas originais. Cancelar mantém a resposta anterior.

O Programador mostra as diferenças e as verificações antes da análise detalhada. Em conversas longas o Orchard reutiliza as mensagens já apresentadas. A barra lateral reúne os agendamentos em **Automatizações**. Os fluxos de ficheiros e pesquisas ficam em **Ferramentas → Regras do projeto**.

## Gerir modelos

Abre o seletor de modelos no canto superior direito e escolhe **[Gerir modelos](Guia-Modelos.md)**. Pesquisa nos modelos instalados, fixa favoritos, oculta entradas do menu rápido e escolhe **Usar** para mudar de modelo.

Em **Catálogo**, pesquisa por utilização ou escreve uma etiqueta do Ollama, por exemplo `gemma3:1b`. Revê a origem, o tamanho estimado e a confirmação antes de transferir. A remoção no Ollama afeta as outras aplicações que partilham esse motor. Os modelos adicionais são de escolha manual.

No Mac podes também adicionar pastas de modelos MLX compatíveis para conversar por texto. O Ollama é opcional. A atualização mantém os modelos existentes e não transfere novos pesos.

### Escolher e comparar modelos

No menu do modelo, **Automático** escolhe um Qwen3.5 original instalado para cada mensagem. Favorece rapidez em pedidos curtos e capacidade em tarefas de análise e programação, consoante a memória disponível. Clica no nome por baixo da resposta para perceberes a escolha. Para voltar à seleção manual, escolhe um modelo pelo nome.

**Desempenho e recursos** mostra a memória, o espaço livre e os tamanhos dos modelos. Se quiseres medir o desempenho, seleciona os modelos e clica em **Testar seleção**. O teste utiliza uma pergunta fixa, local e independente das tuas conversas. A escolha automática e os testes são opcionais.

### Preparar o modelo mais cedo

Em **Definições → Modelos**, ativa **Preparar o modelo ao abrir** e guarda. É opcional e vem desligado. O Orchard tenta carregar o modelo escolhido assim que guardas a opção, ao abrir a aplicação e depois de desbloquear o cofre. Em modo automático prepara o último modelo manual. Cada pedido mantém a escolha automática habitual. A preparação não transfere modelos, não cria conversas nem envia mensagens.

Se a memória disponível for insuficiente, o carregamento fica para o pedido. Podes definir um intervalo de 1, 5, 10 ou 15 minutos de inatividade ou escolher **Libertar memória**. No Ollama, o tempo de retenção é um pedido ao serviço local. O estado e o consumo efetivo dependem também de outras aplicações que o utilizem.

### Respostas longas e raciocínio

- O Orchard mantém o mesmo critério de extensão da resposta em todos os temas. Cada modelo conserva o seu comportamento e os seus limites de contexto.
- Se o raciocínio inicial demorar demasiado, o Orchard passa à resposta direta. O MLX continua no mesmo fluxo. No Ollama há uma única nova tentativa antes de ser apresentada qualquer resposta.
- Em Windows e Linux o Ollama reutiliza o modelo entre pedidos próximos. O Programador avalia uma operação de cada vez e mantém a revisão antes de gravar.

## Ferramentas por projeto

Abre **Ferramentas** na barra lateral ou em **+** junto à mensagem. Confere o projeto selecionado antes de trabalhar com os seus ficheiros. A conversa local continua disponível offline com um modelo instalado.

| Quero… | Onde começar |
|---|---|
| Transformar uma resposta num documento ou organizar uma pasta | [Área de trabalho e automatizações](Guia-Ferramentas.md) para editar e exportar texto, procurar duplicados ou extrair valores de faturas. |
| Explorar outra resposta sem perder a original | [Conversas e equipa](Guia-Conversas.md) para criar ramos, guardar favoritos ou pedir uma análise em quatro etapas ao modelo local. |
| Fazer uma pergunta noutra aplicação | [Voz e atalhos](Guia-Acessos.md) para abrir o acesso rápido, recortar o ecrã, conversar por voz ou transcrever uma gravação. |
| Rever acessos e alterações | [Atividade e permissões](Guia-Ferramentas.md) para consultar ações do projeto e desfazer operações compatíveis. O [Guardian](Guia-Conversas.md#guardian) observa mudanças no computador se o ativares nessa sessão. |
| Consultar um projeto pelo telemóvel | [Orchard Remote](Guia-Ferramentas.md) para autorizar uma sessão HTTPS temporária numa rede privada e escolher o que partilhar. |
| Mudar de computador ou atualizar a app | [Manutenção](Guia-Manutencao.md) para criar e restaurar cópias encriptadas, consultar o espaço ocupado, diagnosticar problemas e procurar versões no GitHub. |

### Agendar uma tarefa

Abre **[Automatizações](Começar.md#automatizações-e-agendamentos) → Descrever tarefa**. Se já tiveres automatizações, escolhe primeiro **Nova automatização**. Escreve «Lembra-me de rever as despesas amanhã às 09:00», escolhe **Preparar proposta** e confere o projeto e a hora antes de autorizar. Também podes acompanhar preços em euros numa página HTTPS pública, comparar excertos de texto ou receber um resumo diário ou semanal das automatizações de um projeto.

Em **Automatizações → Segundo plano e notificações**, podes manter as tarefas ativas ao fechar a janela e permitir avisos genéricos do sistema. Ambas as opções vêm desligadas. O computador tem de estar acordado, o Orchard em execução e o cofre desbloqueado.

## Windows e Linux

A [edição para PC](desktop/README.pt.md) abre numa janela própria e usa os modelos locais do Ollama. No primeiro arranque, o assistente verifica o computador, sugere modelos para rapidez, equilíbrio ou qualidade e pede autorização para instalar o que falta. Partilha com o Mac a interface, a biblioteca e as referências, o cofre opcional, o Agente e o Programador. O ditado em português e inglês funciona offline com os modelos Vosk incluídos. A visão depende do modelo. O OCR, a geração de imagens, alguns comandos e os testes isolados usam componentes locais opcionais. A compilação dos pacotes é feita em cada sistema. Consulta o [guia de instalação e atualização](desktop/README.pt.md) para veres os requisitos.

## Mac

A aplicação requer um Mac com Apple Silicon, macOS 26 ou posterior, Python, MLX e os modelos Qwen locais. O Orchard procura o ambiente `mlx/bin/python` e as pastas `qwen4` e `qwen9` em `~/Library/Application Support/Orchard Works/Pilotagem/v4`. A atualização reutiliza essa instalação e conserva as preferências. Consulta [Privacidade e dados locais](Começar.md#privacidade-e-dados-locais) para localizar os ficheiros.

- Na [Biblioteca](Começar.md#biblioteca-e-fontes), adiciona documentos a um projeto e pesquisa-os offline. Na conversa, clica em **D1** para abrir a passagem consultada e conferir a página do PDF.
- Em **Definições → Privacidade**, podes ativar o [cofre local](Começar.md#cofre-local). A encriptação da base é opcional. Tanto o cofre como as cópias encriptadas de Manutenção exigem libsodium. O cofre não abrange cópias anteriores nem ficheiros externos.
- **+** reúne anexos, análise e criação de imagens, pesquisa, terminal e operações em ficheiros.
- Cola uma captura com **⌘V** ou arrasta um documento. Os modelos Qwen3.5 4B e 9B originais interpretam imagens. O Apple Vision extrai texto localmente.
- Usa **Imagens** para criar, consultar e guardar PNG. O motor opcional Draw Things CLI e os pesos DreamShaper v8 ocupam cerca de 1,53 GB juntos.
- Em **…** podes fixar, arquivar e exportar conversas. **⌘K** pesquisa títulos e mensagens. **Definições → Personalização** permite gerir memórias globais e de projeto.

[Guia de utilização](Começar.md) · [Prompt editável do Programador](Resultados/Prompt-SDD-Orchard.txt) · [Todas as releases](https://github.com/pereira-andre/Orchard-AI/releases)

## Desenvolver o próprio Orchard

Escolhe **+ → Desenvolver o Orchard AI**. Se a pasta do código estiver noutro local, associa a pasta manualmente e seleciona **Programador**. O Programador segue o desenvolvimento orientado por especificações (SDD). Antes de editar, o modelo tem de indicar objetivo, critérios de aceitação e como verificar o resultado. O serviço exige revisão e `finish_changes` para propor alterações.

**Testar e compilar** verifica o código atual sem pedir alterações ao modelo. Se o modelo propuser uma alteração, revê os testes e as diferenças antes de aplicar. A instalação tem uma confirmação própria. Depois de instalar a partir do Programador, fecha e reabre a app em três minutos para confirmar o arranque.

**Definições → Avançado → Recuperação do Programador** permite repor o código e a app separadamente. Se a app não abrir, fecha-a e usa `~/Library/Application Support/Orchard AI/Repor Orchard.command`, quando disponível. Para confirmar, escreve `REPOR` ou `RESTORE`.

## Versões disponíveis

| Release | Destaque | Pacote para Mac |
|---|---|---|
| [4.1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.1.0) | Copiloto da Mesa, diagnóstico, leituras paralelas, reprodução e biblioteca de circuitos | [Orchard-AI-4.1.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Mac-arm64.zip) |
| [4.0.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.0.1) | Proteção de rascunhos, horários e verificação de agentes | [Orchard-AI-4.0.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.0.1/Orchard-AI-4.0.1-Mac-arm64.zip) |
| [4.0.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.0.0) | Equipas permanentes, inspeção dos cabos e atualização de subcircuitos | [Orchard-AI-4.0.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.0.0/Orchard-AI-4.0.0-Mac-arm64.zip) |
| [3.9.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.9.0) | Cabos com tipos, memória, eventos, relatórios e subcircuitos reutilizáveis | [Orchard-AI-3.9.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.9.0/Orchard-AI-3.9.0-Mac-arm64.zip) |
| [3.8.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.8.0) | Edição guiada da Mesa, condições e recuperação de rascunhos | [Orchard-AI-3.8.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.8.0/Orchard-AI-3.8.0-Mac-arm64.zip) |
| [3.7.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.7.0) | Simulação, aprovações, execução passo a passo, modelos de circuito e histórico de versões na Mesa | [Orchard-AI-3.7.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.7.0/Orchard-AI-3.7.0-Mac-arm64.zip) |
| [3.6.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.6.0) | Centro de controlo de agendamentos, recursos e permissões | [Orchard-AI-3.6.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.6.0/Orchard-AI-3.6.0-Mac-arm64.zip) |
| [3.5.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.5.0) | Pausa global, proteção de rascunhos, validação de circuitos e recuperação da pesquisa | [Orchard-AI-3.5.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.5.0/Orchard-AI-3.5.0-Mac-arm64.zip) |
| [3.4.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.4.1) | Interface e ditado em inglês e português no Mac, Windows e Linux | [Orchard-AI-3.4.1-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.4.1/Orchard-AI-3.4.1-Mac-arm64.zip) |
| [3.4.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v3.4.0) | Mesa de agentes nos três sistemas e LocalMaxxer opcional no Mac | [Orchard-AI-3.4.0-Mac-arm64.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v3.4.0/Orchard-AI-3.4.0-Mac-arm64.zip) |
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

## Atualizar o Mac para a versão 4.1.0

As compilações compatíveis da 1.4, 1.5, 2.0, 2.1, 2.2, 2.2.1, 2.5.0, 2.6.0, 3.0.0, 3.0.1, 3.1.0, 3.2.0, 3.3.0, 3.4.0, 3.4.1, 3.5.0, 3.6.0, 3.7.0, 3.8.0, 3.9.0, 4.0.0 e 4.0.1 podem passar diretamente à 4.1.0. Fecha o Orchard com **⌘Q** e guarda uma cópia privada de `~/Library/Application Support/Orchard AI`.

Na [release 4.1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v4.1.0), descarrega o ZIP **Mac-arm64**, o [instalador .command](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Instalar-Orchard-AI-4.1.0.command) e [SHA256SUMS.txt](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/SHA256SUMS.txt) para a mesma pasta. Nessa pasta, verifica as duas somas no Terminal.

```sh
grep -E 'Mac-arm64|[.]command$' SHA256SUMS.txt | shasum -a 256 -c -
```

Se ambas estiverem corretas, abre `Instalar-Orchard-AI-4.1.0.command` e escreve `INSTALAR` ou `INSTALL` para confirmar. O instalador guarda a aplicação anterior. Confirma a versão e abre uma conversa anterior.

Para as versões seguintes, usa [Ferramentas → Manutenção → Atualizações](Guia-Manutencao.md#atualizar-pelo-github). A consulta integrada usa a GitHub CLI ou um token de leitura. A procura automática é opcional e a instalação exige confirmação.

## Recuperar uma versão

**Antes de abrir uma versão sem suporte para o cofre, desativa a encriptação na 4.1.0.** Pausa os agentes e as automatizações antes de recuar. A 2.5.0 apresenta os resumos e as tarefas com preço, excertos ou lembrete adicional como lembretes locais. Evita editá-los nessa versão para conservar as regras da 2.6.0.

1. Fecha o Orchard AI com **⌘Q**. Guarda uma cópia da app atual e da pasta `~/Library/Application Support/Orchard AI` antes de abrir uma versão antiga. As versões partilham a base de dados local.
2. Escolhe uma versão em [Releases](https://github.com/pereira-andre/Orchard-AI/releases) e descarrega o ZIP para Mac dessa versão e **SHA256SUMS.txt**. Os ficheiros “Source code” contêm o código do projeto. Para usar a aplicação, escolhe o ZIP com o nome Orchard-AI.
3. Para verificar o pacote da 2.6.0, por exemplo, executa `shasum -a 256 Orchard-AI-2.6.0-Mac-arm64.zip` na pasta da transferência e compara o valor do ZIP escolhido com a linha correspondente em SHA256SUMS.txt.
4. Descomprime o ZIP. Guarda a versão atual fora de `~/Applications` e copia **Orchard AI.app** para essa pasta. Abre a app e confirma o modelo, uma conversa e a função de que precisas. Se houver problemas, fecha-a e repõe a cópia anterior.

As aplicações têm assinatura local. Se o macOS impedir a abertura de um pacote descarregado, usa a cópia local de confiança ou recompila o código da versão pretendida. A reposição da app mantém o código do projeto inalterado.

## Código desta versão

A versão 4.1.0 mantém o histórico e reutiliza os modelos já instalados. A pesquisa de documentos usa um índice local de palavras e dispensa modelos adicionais. As novas tabelas são criadas ao abrir o serviço. O gerador opcional é instalado em separado, conforme o [guia de imagens](Começar.md#imagens).

Com as ferramentas de compilação do Xcode instaladas, executa `./build.sh` na raiz do projeto. A aplicação compilada fica em `build/Orchard AI.app`.

## Manter o histórico

O arquivo local de releases no Mac fica em `Resultados/Releases/`. As pastas de compilação, os ZIPs e os registos de execução ficam fora do controlo de versões.

Para publicar uma fase nova, confirma primeiro a versão e o número da compilação em `Info.plist`. Testa a aplicação, revê as alterações, cria um commit e uma etiqueta nova. Publica os pacotes dos três sistemas, o instalador do Mac e as somas de verificação numa release com a mesma etiqueta. Preserva as etiquetas anteriores para permitir a recuperação.

## Direitos de autor

© 2026 André Pereira. Todos os direitos reservados. Orchard Works é a designação do projeto. Consulta o [aviso de direitos de autor](LICENSE.txt). As dependências, bibliotecas e modelos de terceiros mantêm as licenças dos respetivos titulares.

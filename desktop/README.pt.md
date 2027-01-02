# Orchard AI 4.1.0 para Windows e Linux

[English](README.md) · [Apresentação do Orchard AI](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/README.pt.md) · [Guia da Mesa](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.md)

O Orchard usa português quando o sistema está em português e inglês nos restantes casos. Para escolheres o idioma, abre **Definições → Geral → Idioma / Language** ou **Settings → General → Language / Idioma**. Escolhe **Português (Portugal)**, **English** ou **Idioma do sistema** e guarda. Termina a tarefa em curso e guarda os rascunhos antes de mudar de idioma. A janela volta a abrir com os mesmos projetos e conversas.

## Rever um circuito e reproduzir o percurso na Mesa

Abre **Modelos** para pré-visualizar um desenho. Escolhe **Abrir como rascunho** e depois **Testar → Diagnóstico e previsão** para verificar as ligações e o tempo previsto. Os circuitos compatíveis podem ler até três sites, ficheiros ou imagens independentes em paralelo. Revê os acessos às origens antes de executar. Os agentes correm em sequência.

Em **Testar → Copiloto**, pergunta ao modelo local onde acrescentar uma aprovação. Podes rever, aplicar e desfazer a alteração proposta. Depois de executar, abre **Testar → Histórico de execuções** para seguir o percurso sem repetir ações. [Consulta o guia ilustrado](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.md#reutilizar-um-circuito-da-biblioteca).

## Agentes reutilizáveis e trabalho em equipa

1. Abre um projeto e escolhe **Mesa de agentes → Equipa**. Escolhe uma sugestão como a Marta para pesquisa ou começa do zero. Para criar outro perfil, clica em **Novo agente**.
2. Define o nome, a função e as instruções. Escolhe **Atual** para acompanhar o modelo selecionado ou escolhe um modelo instalado. Abre **Projetos e limites** para escolher os projetos autorizados e limitar o tamanho da entrada e as chamadas ao modelo por execução. Revê as opções antes de guardar.
3. Arrasta uma inicial da barra lateral ou escolhe um perfil num bloco **Agente** ou **Supervisor**. Para criar uma sequência, usa **Equipa → Criar circuito**. Seleciona a Marta, o Duarte e a Sofia por esta ordem. Escreve o pedido e escolhe **Abrir na Mesa**. Cada agente recebe a resposta anterior. Podes usar o último agente como supervisor para verificar a resposta anterior e parar se a recusar.
4. Usa **Testar → Simular com amostras** para ensaiar a sequência. Podes indicar uma resposta de exemplo para cada agente. Quando quiseres avançar, escolhe **Executar** e revê os acessos. A execução real exige os modelos selecionados. Guarda o circuito em separado.

**Memória**, **Biblioteca** e **Visão** começam desligadas. A memória conserva até 2 000 caracteres do último resultado bem-sucedido de cada agente em cada projeto. Usa o ícone de memória em **Equipa** para a consultar ou apagar. Retirar o acesso a um projeto elimina a memória desse agente nesse projeto. Desativar a memória apaga as memórias desse agente em todos os projetos. A biblioteca usa a entrada para procurar fontes no projeto atual. A visão permite que um modelo compatível receba uma imagem ligada ao agente.

Usa **Equipa → Todos os projetos** para gerir perfis, incluindo agentes sem acesso ao projeto atual. Os blocos associados usam o perfil mais recente. Revê os agendamentos afetados depois de editar um agente.

## Relatórios e avisos na Mesa

Estes dois exemplos funcionam sem modelo nem Internet. [Vê as capturas de ecrã no GitHub](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/README.pt.md#relatórios-e-avisos-na-mesa).

- **Mesa de agentes → Exemplos → Relatório de entregas** extrai as paragens do JSON da encomenda e numera-as. Abre **Cabos** para seguir os tipos de dados. Escolhe **Testar → Simular com amostras** para conferir a lista. Para criar o PDF, escolhe **Executar** e revê os acessos. Abre **Caixa → Guia de entrega.pdf → Guardar como…** para escolher uma pasta.
- **Detetar alterações** compara a entrada com o valor anterior. Executa uma vez, muda o estado e volta a executar para receber um aviso. Em **Dados**, podes consultar e apagar os valores guardados. **Memória** e **Base de dados** guardam valores que outros circuitos do projeto podem consultar. Cada **Variável** dura uma execução.

Usa **Espera** para aguardar um intervalo, um sinal manual ou um aviso do projeto. **Biblioteca** devolve excertos com fontes. Liga **Imagem** diretamente a um **Agente** com visão para analisar um PNG ou JPEG. Um **Subcircuito** incorpora uma cópia fixa. Escolhe **Comparar versões** para ver as diferenças em relação ao desenho guardado. Escolhe **Manter cópia** ou **Atualizar cópia**. Se houver vários desenhos com o mesmo nome, indica qual comparar. A atualização altera o rascunho. Revê os acessos antes de o executar.

## Montar um circuito na Mesa

Em **Simples**, escolhe uma entrada. Ao escolheres o passo seguinte, o Orchard liga-o ao bloco selecionado. **Avançado** mostra todos os blocos. Larga um cabo no vazio para ver opções compatíveis, usa **+** num cabo para inserir um passo ou procura com **Ctrl K**. Com Shift, clica em vários blocos para os agrupar ou duplicar. O alfinete cria uma nota. Clica ou arrasta no minimapa para navegar em desenhos maiores. Usa **Ir para um bloco** para procurar por nome ou tipo no desenho atual.

Escolhe **Inspecionar** para seguir um cabo durante uma execução ou simulação. Seleciona uma ligação para consultar o estado e uma amostra do valor. Usa as setas para mudar de cabo. A opção **Sobrepor painel à Mesa** mantém a escala do desenho. Escolhe **Fixar painel lateral** para voltar a colocar os resultados ao lado.

Experimenta **Exemplos → Triagem de pedidos** com «Não é urgente. Entregar na segunda-feira.» A regra **Sem negação direta** reconhece negações em português e inglês e envia este pedido para a fila normal. As regras **Contém** existentes mantêm o significado literal. Para testar um limite, liga **Número** ou uma contagem de palavras a **Condição**. Para testar os dois ramos, liga **Decisão**, define **Texto igual a** como `true` e alterna entre verdadeiro e falso.

A **gravação automática** é opcional. Quando ativa, guarda um rascunho de recuperação por projeto neste computador. Mudar posições, nomes, notas ou grupos conserva o horário e o último resultado. Uma alteração a uma entrada, operação ou ligação exige nova revisão. Uma recusa do Supervisor interrompe essa execução sem contar como falha técnica.

## Testar um circuito antes de o executar

1. Abre **Mesa de agentes → Testar → Verificar blocos** para localizar entradas em falta, ligações inválidas, ficheiros e modelos. Escolhe **Simular com amostras** para seguir o percurso offline com dados de exemplo. A simulação ignora as esperas e usa dados temporários. Mantém intactos os ficheiros, os registos do projeto, a caixa e as permissões. Dispensa modelos e ligações a sites.
2. **Executar passo a passo** inicia uma execução real. Revê cada entrada e decide se queres continuar. Acrescenta **Aprovação** para exigir uma decisão tua mesmo numa execução normal. Sem confirmação, a execução para ao fim de cinco minutos. Um circuito com este bloco não pode ser agendado.
3. O **Supervisor** pede a um modelo local que avalie o texto segundo os teus critérios. Se o aceitar, passa a entrada original. O modelo pode enganar-se. Usa **Aprovação** para decisões que queiras tomar pessoalmente.
4. **Testar → Execuções desta sessão** mantém excertos de até cinco execuções manuais até limpares a lista ou fechares a Mesa. Quando **Repetir a partir da falha** estiver disponível, tens 15 minutos para corrigir o bloco e tentar de novo. O Orchard pode reutilizar leituras e respostas de agentes. Repete as revisões e pede de novo os acessos. Inicia uma nova execução para circuitos com perfis de equipa, **Memória**, **Comparar**, **Base de dados**, **Espera**, **Imagem**, **Biblioteca**, **Notificação**, **Documento** ou **Subcircuito**.

Abre o menu **Mesa de agentes** para aceder a **Modelos de circuito** e **Versões anteriores**. Os modelos são cópias independentes no projeto. Cada circuito mantém até 12 desenhos anteriores. Ao abrir uma versão, recebes um rascunho. Guardar alterações ao funcionamento pausa o agendamento. Estes registos incluem textos e definições dos blocos. Podes apagar modelos e limpar versões separadamente. Ao partilhar em JSON, só vai o desenho selecionado.

## Centro de controlo

Abre **Automatizações → Centro de controlo** para ver agentes, lembretes, regras e circuitos. Filtra por projeto ou escolhe tarefas em curso, agendadas ou com erro. Seleciona uma tarefa para ver os acessos e a atividade recente. Podes interromper uma execução, pausar o agendamento ou rever a próxima ação antes de a autorizar. Para os circuitos, o Orchard abre o desenho correspondente na Mesa.

- **Histórico** mostra a atividade recente e os erros. Os circuitos agendados conservam o último resultado e o estado e a hora de até dez execuções.
- **Permissões** reúne agendamentos ativos, monitorização local e acesso remoto. **Pausar todos os projetos** abrange todos os projetos mesmo com um filtro ativo. A monitorização e o acesso remoto têm botões próprios para os interromper.
- **Recursos** mostra memória disponível, espaço livre, modelos selecionado e carregado, CPU e pico de memória do serviço Orchard. Os motores dos modelos podem consumir recursos adicionais.

## Fiabilidade e recuperação de rascunhos

- **Automatizações → Pausar todas** interrompe os agentes e pausa os horários de todos os projetos, incluindo a Mesa e as regras do projeto. As conversas normais, a monitorização do computador e as cópias de segurança têm controlos próprios. Antecipar um lembrete por intervalo mantém a próxima hora prevista.
- **Retomar sessão** é opcional. Quando ativado, também recupera os rascunhos locais da Área de trabalho por projeto. Guarda ou descarta alterações pendentes antes de mudar de idioma. Guarda as propostas de IA e os circuitos duplicados antes de sair da Mesa.
- Numa pesquisa direta ou pedido de terminal, os anexos ficam na caixa de mensagem. Se o resumo não tiver citações válidas, o Orchard tenta de novo com os mesmos excertos locais. Se continuar sem conseguir validar a síntese, mostra um excerto identificado.
- A Mesa verifica modelos e ficheiros necessários antes da execução. Na extração de campos simples, pode comparar valores literais com a entrada. Revê os resultados de tarefas abertas antes de os usar.

## Mesa de agentes

Escolhe um projeto e abre **Mesa de agentes → Exemplos → Triagem de pedidos → Executar**. Este circuito funciona offline, mesmo sem modelo. Para experimentar **Revisão por dois agentes**, usa o Ollama local. Cada agente pode usar o modelo atual ou outro modelo instalado. A integração opcional com o LocalMaxxer é exclusiva do Mac.

Escolhe **Guardar** para manter o desenho em JSON na [base de dados local](#dados-cofre-e-agendamentos). No canto superior esquerdo, abre **Mesa de agentes** para reabrir, duplicar, apagar, [exportar ou importar circuitos](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.md#partilhar-um-circuito-em-json). O Orchard lê JSON da v1 à v5. Uma referência à equipa em qualquer parte do desenho, incluindo num subcircuito, exige a v5 e o Orchard 4.0 ou posterior. A exportação desfaz a associação ao perfil. Depois de importar, escolhe um agente local para cada um desses blocos ou usa **Desligar** para configurar um bloco normal. O texto simples inclui os nomes dos blocos, as tarefas adicionais e os desenhos incorporados, mesmo com o cofre ativo. Revê o conteúdo antes de partilhar. A importação abre uma cópia por guardar, sem autorizações, horários, resultados, entregas da caixa ou valores guardados no projeto.

Usa o relógio junto a **Guardar** para agendar um circuito guardado. Revê as origens, os dados guardados, as entregas e a frequência antes de autorizar. A **Aprovação** e os sinais manuais exigem execução manual. O [guia da Mesa](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Mesa.md) explica como testar blocos e consultar o último resultado.

## Preparar o modelo mais cedo

Em **Definições → Modelos**, ativa **Preparar o modelo ao abrir** e guarda. É opcional e vem desligado. O Orchard tenta carregar em memória o modelo local escolhido agora, ao abrir a aplicação e depois de desbloquear o cofre. Em modo automático prepara o último modelo manual. Cada pedido mantém a escolha automática habitual. A preparação não transfere modelos, não cria conversas nem envia mensagens.

Se a memória disponível for insuficiente, o carregamento fica para o pedido. Podes definir um intervalo de 1, 5, 10 ou 15 minutos de inatividade ou escolher **Libertar memória**. No Ollama, o tempo de retenção é um pedido ao serviço local. O estado e o consumo efetivo dependem também de outras aplicações que o utilizem.

## Conversas e modos

Usa as setas no menu **Conversa**, **Agente** e **Programador**. Enter seleciona e Esc fecha. As sugestões de modo são opcionais. A pasta só é usada depois de escolheres o modo. Ao retomar uma conversa, confirma a mudança de modo se quiseres repetir o pedido com as ferramentas originais. Cancelar mantém a resposta anterior.

O Programador mostra as diferenças e as verificações antes da análise detalhada. Em conversas longas o Orchard reutiliza as mensagens já apresentadas. Na barra lateral, **Automatizações** reúne as tarefas agendadas. Os circuitos têm um relógio próprio na **Mesa de agentes**. Os fluxos de ficheiros e pesquisas ficam em **Ferramentas → Regras do projeto**.

O Orchard abre numa janela própria. Podes conversar, pesquisar na biblioteca, ditar e trabalhar com ficheiros sem abrir um navegador. Quando escolhes uma ligação externa, o Orchard pede ao sistema que a abra no navegador habitual.

## Abrir e atualizar

Em [versões publicadas no GitHub](https://github.com/pereira-andre/Orchard-AI/releases), confirma o número da versão, descarrega o pacote x64 do teu sistema e extrai **a pasta completa**. O executável precisa dos recursos e bibliotecas que o acompanham. O pacote inclui a janela Electron e o serviço Python. Para usar a aplicação distribuída, não precisas de instalar Python ou Node.js.

- **Windows x64** — extrai o [ZIP para Windows](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Windows-x64.zip) e abre `OrchardAI.exe`.
- **Linux x64** — extrai o [arquivo TAR.GZ para Linux](https://github.com/pereira-andre/Orchard-AI/releases/download/v4.1.0/Orchard-AI-4.1.0-Linux-x64.tar.gz) e executa `./OrchardAI` dentro da pasta extraída, numa sessão gráfica e com uma conta sem privilégios de administrador. Se o sistema recusar o arranque, confirma que permite o isolamento de processos do Chromium e tem as bibliotecas gráficas e de áudio necessárias.

Antes de atualizar, sai do Orchard com **Ctrl+Q** e faz uma cópia privada da pasta de dados indicada abaixo. Extrai a nova versão para uma pasta separada. Deixa a anterior intacta até confirmares que as conversas e os projetos aparecem na nova janela.

A partir da 3.0.0, também podes procurar versões em [Ferramentas → Manutenção → Atualizações](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Manutencao.md#atualizar-pelo-github). O atualizador integrado usa a GitHub CLI ou um token de leitura. A app verifica a transferência antes de preparar a nova pasta portátil. Sai da aplicação anterior antes de abrir o novo executável.

## Outras famílias de modelos

Em **[Gerir modelos](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Modelos.md)**, escolhe um modelo instalado ou abre **Catálogo**. Escreve uma etiqueta do Ollama, revê a proposta e confirma a transferência. A pesquisa, os favoritos e os filtros permitem reduzir a lista no menu. Escolhe **Usar** para mudar de modelo. As funções de visão, ferramentas e raciocínio dependem do modelo instalado.

## Conversas e programação

Nas conversas normais, o Ollama pode manter o modelo na memória até 90 segundos entre pedidos. Se escolheres um minuto de inatividade, o intervalo desce para 60 segundos. As conversas temporárias e os testes de desempenho continuam a pedir a libertação imediata do modelo.

Se o raciocínio inicial esgotar o contexto ou demorar 40 segundos no Programador ou 120 segundos na conversa sem produzir texto ou uma operação, o Orchard tenta uma vez em modo direto. A preferência de raciocínio mantém-se para o pedido seguinte. Uma resposta já iniciada não é repetida.

Quando o Programador recebe várias operações juntas, valida o formato de todas, avança apenas com a primeira na cópia e pede ao modelo que reavalie a tarefa com o resultado real. Continua a ser necessário rever as diferenças e autorizar a gravação no projeto. Uma verificação de sintaxe não substitui testes funcionais.

## Configuração inicial

Quando ainda não existem modelos disponíveis, o Orchard abre o assistente **Preparar o Orchard**. Se já tens um Ollama a funcionar com modelos locais, podes continuar a usá-los. Abre o assistente no menu do modelo ou em **Definições → Modelos → Modelos e componentes**.

1. Compara **Rapidez**, **Equilíbrio** e **Qualidade**. Vê a memória, os processadores lógicos, a placa gráfica quando identificada e o espaço livre. O perfil equilibrado vem selecionado numa instalação nova. Podes escolher só o motor e decidir o modelo mais tarde.
2. Abre **Componentes opcionais** se quiseres OCR, leitura em voz alta ou isolamento de comandos. Os extras começam desmarcados. Só aparecem opções de instalação compatíveis com o sistema detetado.
3. Escolhe **Rever e autorizar**. Confirma os componentes, a origem, o tamanho estimado, as permissões e o arranque local na janela de confirmação. **Agora não** permite usar a biblioteca e adiar a configuração. Podes cancelar uma transferência. Componentes já instalados mantêm-se e uma operação do gestor do sistema em curso pode ter de terminar.
4. Com a configuração concluída, o modelo selecionado fica ativo. Podes mudar a escolha sem remover os outros modelos.

O Orchard consulta o Ollama em `127.0.0.1:11434`. Se o serviço estiver parado, procura uma instalação habitual e pede autorização antes de o iniciar. Se faltar, transfere o pacote oficial do [Ollama 0.40.26](https://github.com/ollama/ollama/releases/tag/v0.40.26) para Windows ou Linux x64. Confirma o tamanho e o SHA-256 antes de extrair. A instalação privada fica na pasta de dados do Orchard, em `Ollama-v0.40.26`, e os seus modelos em `Models`. Não requer privilégios de administrador nem cria serviços de sistema. As instalações existentes usam a localização de modelos do Ollama. Nesse caso, se os modelos estiverem noutra unidade, verifica também o espaço nessa unidade.

A deteção inicial é local. Para instalar, o Orchard precisa de Internet para os componentes em falta e o Ollama obtém o modelo escolhido do seu registo. O pacote do motor tem cerca de 1,8 GB, além do modelo. Durante a instalação é necessário espaço temporário para a descompressão. Os modelos, ficheiros do motor e componentes do sistema ficam fora do cofre. O serviço iniciado pelo Orchard acompanha a aplicação e termina quando sais da aplicação ou bloqueias o cofre. Podes desativar o arranque automático no assistente. Um serviço já ativo antes da abertura do Orchard fica sob o teu controlo.

### Como interpretar as recomendações

As sugestões comparam os tamanhos da [família Qwen3.5](https://ollama.com/library/qwen3.5/tags) entre 0,8B e 27B. O Orchard estima a margem para o sistema e o contexto de conversa. Usa o paralelismo do processador e a memória gráfica dedicada disponível para ajustar os perfis. Se os recursos forem limitados, dois ou três perfis podem sugerir o mesmo modelo. O tamanho da transferência pode variar com a versão e os ficheiros já existentes. A velocidade e a qualidade reais dependem da tarefa e dos controladores.

### Componentes opcionais

No Windows, o assistente usa o WinGet para instalar o Tesseract quando o Instalador de Aplicações estiver disponível. No Linux, procura um gestor suportado (APT, DNF ou pacman) e autorização gráfica via polkit para o Tesseract, espeak-ng e bubblewrap. O sistema pode pedir privilégios de administrador. O Orchard não recebe a palavra-passe. Se o gestor não estiver disponível, segue as instruções manuais abaixo. Docker, imagens de contentor e o gerador de imagens com os respetivos pesos continuam a ser instalações à parte.

## Escolha automática e desempenho

Abre o menu do modelo e escolhe **Automático**. Esta opção está disponível com os identificadores locais `qwen3.5:0.8b`, `qwen3.5:2b`, `qwen3.5:4b`, `qwen3.5:9b` ou `qwen3.5:27b`. Para cada pedido o Orchard verifica a memória e as capacidades indicadas pelo Ollama, incluindo visão, ferramentas e raciocínio quando necessários. Favorece rapidez em pedidos curtos e capacidade em código e análise. Podes abrir o motivo por baixo da resposta. Escolhe um nome no menu para retomar o controlo manual ou usar outras variantes.

Em **Desempenho e recursos**, consulta a RAM estimada e o espaço livre no volume de dados. Seleciona até oito modelos e clica em **Testar seleção**. O Orchard envia ao Ollama local uma pergunta fixa por modelo, em sequência, com até 48 tokens de resposta. O teste dispensa o histórico, os anexos e as ferramentas. Se cancelares, os resultados completos mantêm-se.

O tempo até ao primeiro texto inclui o carregamento. A velocidade de geração é medida em tokens por segundo. A memória indica a alocação comunicada pelo Ollama quando disponível. Durante o teste, o Orchard pede a libertação do modelo após cada resposta. Os resultados ficam na base local e permitem estimar a rapidez de respostas curtas. **Limpar resultados** remove as medições e mantém os modelos. Se alterares os modelos fora do Orchard, usa **Atualizar lista** antes de testar.

## Conversar e consultar fontes

1. Se preferires gerir o motor por tua conta, instala ou atualiza o [Ollama](https://ollama.com/download) e confirma que está a correr. Podes obter um modelo manualmente com `ollama pull qwen3.5:4b`.
2. Em **Definições → Modelos**, clica em **Atualizar lista** e escolhe um modelo instalado. O Orchard acrescenta `:local` aos pedidos de execução. Se o serviço recusar o sufixo, atualiza o Ollama.
3. Em **Biblioteca → Adicionar documentos**, escolhe uma nota ou um PDF. Experimenta «Quais são as datas importantes? Cita as fontes.» Abre a referência **D1** para verificar o excerto e a página. A pesquisa manual na biblioteca funciona mesmo sem modelo.

O raciocínio, a visão e a utilização de ferramentas dependem das capacidades do modelo. Os modelos MLX do Mac não são incluídos nos pacotes para PC. Podes guardar uma conversa como Markdown ou PDF.

## Ferramentas

Abre **Ferramentas** na barra lateral ou em **+** junto à mensagem. Escolhe primeiro o projeto com que queres trabalhar.

- [Área de trabalho e automatizações](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Ferramentas.md) — numa conversa normal, abre uma resposta na área de trabalho, edita o texto e guarda um documento na pasta associada. Se ainda não associaste uma pasta, escolhe o destino na janela do sistema. Em **Automatizações → Nova regra**, podes agendar a procura de duplicados ou uma pesquisa na Internet. Revê o destino e a frequência dos pedidos antes de autorizar.
- [Conversas e equipa](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Conversas.md) — cria ramos, marca respostas favoritas ou pede uma análise em quatro etapas ao modelo local. **Retomar sessão** permite guardar os rascunhos de texto e a posição de leitura se o ativares. Para conversar sem guardar o texto no histórico, escolhe **Conversa temporária**.
- [Voz e atalhos](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Acessos.md) — ativa **Atalho global** para usar **Ctrl + Shift + Espaço** durante a sessão, se o ambiente gráfico o permitir. Também podes recortar uma captura de ecrã, transcrever uma gravação local ou autorizar a conversa por voz.
- [Atividade e permissões](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Ferramentas.md) — consulta ações do projeto e desfaz operações de ficheiros compatíveis. O [Guardian](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Conversas.md#guardian) permite observar alterações no computador durante a sessão. A cobertura depende das permissões do sistema.
- [Orchard Remote](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Ferramentas.md) — autoriza um telemóvel numa rede privada, escolhe as permissões e mantém o Orchard em execução. A sessão HTTPS dá acesso apenas ao projeto escolhido e termina ao bloquear o cofre, sair ou atingir oito horas.
- [Manutenção](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Guia-Manutencao.md) — cria uma cópia encriptada da base, migra o histórico entre Mac, Windows e Linux, verifica o espaço ocupado e consulta o diagnóstico local.

## Documentos, fotografias e voz

- Cada documento pode ter até 20 MiB e 600 000 caracteres. O Orchard lê texto, código, CSV, RTF, DOCX, XLSX, PPTX, OpenDocument, EPUB, EML, IPYNB e PDF sem encriptação e com cópia permitida. Um PDF pode ter até 600 páginas, com OCR até 32 páginas digitalizadas.
- As fotografias podem ter até 80 megapíxeis e 16 384 píxeis por lado. Os formatos incluem PNG, JPEG, WebP, HEIC, HEIF, AVIF, GIF, TIFF, BMP, ICO e ICNS. Para imagens animadas, só é usado o primeiro fotograma. Uma fotografia anexada pode ser analisada por um modelo com visão. A biblioteca guarda apenas o texto reconhecido na imagem.
- Para reconhecer texto em imagens e digitalizações, instala o [Tesseract OCR](https://tesseract-ocr.github.io/tessdoc/Installation.html) e os dados de português (`por`) ou inglês (`eng`). Em Debian ou Ubuntu, os pacotes são `tesseract-ocr`, `tesseract-ocr-por` e `tesseract-ocr-eng`. No Windows usa a pasta habitual `Tesseract-OCR` em `Program Files`. Também podes colocar a instalação completa na subpasta `OCR` dos dados do Orchard, com `tesseract.exe` ou `tesseract` e a pasta `tessdata`. Confere as transcrições com o original, sobretudo números e nomes.
- O ditado funciona offline com os modelos de português e inglês do Vosk incluídos no pacote. O modelo inglês ocupa cerca de 40 MB adicionais. A aplicação escolhe o idioma do ditado conforme a interface. Autoriza o microfone e dita em excertos de até 25 segundos. Para ouvir as respostas, o Windows usa a síntese de voz local e dá preferência a uma voz instalada no idioma da interface. No Linux instala `espeak-ng`.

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

Para usar `/testar` ou `/test` **no código do próprio Orchard**, cria também a imagem de desenvolvimento na raiz do repositório, com Python e Docker instalados. Este passo inicial usa a rede.

```sh
python -c "print('FROM python:3.12-slim\nCOPY requirements-build.txt /tmp/\nRUN python -m pip install --only-binary=:all: -r /tmp/requirements-build.txt')" | docker build -f - -t orchard-dev-local:3.12 desktop
```

## Dados, cofre e agendamentos

A pasta de dados é `%LOCALAPPDATA%\Orchard AI` no Windows e `$XDG_DATA_HOME/orchard-ai` ou `~/.local/share/orchard-ai` no Linux. Não há sincronização automática entre computadores.

**Antes de ativar o cofre ou migrar o histórico**, fecha a aplicação e guarda uma cópia privada da pasta de dados. Por predefinição a base `Orchard.sqlite` fica sem encriptação adicional. Em **Definições → Privacidade → Cofre local**, podes protegê-la com uma palavra-passe de pelo menos 12 caracteres. A ativação admite bases até 128 MiB. Guarda a palavra-passe num local seguro. O Orchard não a recupera. Os ficheiros exportados, as pastas dos projetos, os modelos e as cópias manuais da pasta de dados ficam fora do cofre. Os ficheiros de cópia criados em **Manutenção → Cópias** têm encriptação própria. Ao migrar, transfere também os documentos originais em separado. O restauro portátil deixa de fora os registos de **Dados**, as entregas da **Caixa** da Mesa, os perfis de equipa e as memórias dos agentes. Guarda os ficheiros importantes antes de migrar. Recria os agentes e associa-os aos blocos restaurados. O restauro substitui o histórico do destino e deixa os agentes e circuitos em pausa. Volta a associar as pastas dos projetos e revê os acessos.

Em **Automatizações**, escolhe **Descrever tarefa** ou um formulário. Se já tiveres automatizações, começa por **Nova automatização**. Revê o projeto, os destinos e os horários antes de autorizar. Podes criar lembretes, vigiar sites HTTPS públicos e ficheiros de texto ou resumir a atividade das automatizações de um projeto. Consulta o [guia de tarefas](https://github.com/pereira-andre/Orchard-AI/blob/v4.1.0/Começar.md#automatizações-e-agendamentos) para configurar preços em euros, excertos opcionais e lembretes adicionais. Se voltares à 2.5.0, pausa primeiro os agentes. Essa versão trata estas regras avançadas e os resumos como lembretes locais.

### Segundo plano e notificações

Em **Automatizações → Segundo plano e notificações** tens duas opções independentes, desligadas de origem para todos os projetos.

- **Continuar ao fechar a janela** mantém o Orchard e as automatizações autorizadas em execução. Para voltar, usa o ícone na área de notificação ou abre o Orchard de novo. Se a criação do ícone falhar, a janela fica minimizada. Para terminar a aplicação, escolhe **Sair do Orchard AI** no menu do ícone ou usa **Ctrl+Q** na janela.
- **Notificações do sistema** mostra um aviso genérico quando o sistema o permite. No Windows, se faltar o atalho no menu Iniciar, o Orchard pede autorização para o criar. O atalho aponta para a pasta atual e permanece ao desligares os avisos. Se mudares a aplicação de pasta, verifica o destino do atalho. No Linux, o ícone e os avisos dependem do ambiente gráfico.

Mantém o computador acordado e o cofre desbloqueado. Ao retomar, cada tarefa vencida corre uma única vez. Consulta **Automatizações → Por ler** mesmo que não recebas uma notificação.

As pesquisas na Internet, as verificações de sites e a procura de atualizações fazem pedidos externos. Uma regra autorizada de pesquisa pode repetir a consulta segundo o horário escolhido. Para a interromper, abre **Ferramentas → Regras do projeto** e escolhe **Parar** na regra. Se configurares o n8n local em `127.0.0.1:5678`, cada envio manual exige confirmação. O destino posterior dos dados depende do fluxo configurado.

Retirar um livro da biblioteca mantém os excertos já guardados nas conversas. Apagar uma conversa também remove as imagens dessa conversa da galeria. Guarda primeiro os PNG que queres conservar.

## Compilar a partir do código

Usa o sistema de destino x64, Python 3.12 num ambiente virtual limpo e Node.js 24. A janela usa Electron 45.8.2. A preparação e a compilação precisam de Internet para obter dependências e os dois modelos de ditado. Executa os comandos na raiz do projeto.

```sh
python -m pip install --only-binary=:all: -r desktop/requirements-build.txt
npm ci --prefix desktop --ignore-scripts
node desktop/node_modules/electron/install.js
python -m unittest discover -s desktop -v
python desktop/build.py
```

O pacote fica em `artifacts/`. Os testes de documentos e imagens usam ficheiros sintéticos e simulam o motor de geração. Para validar o computador de destino, abre o pacote, anexa uma fotografia, importa uma digitalização e confirma a página indicada na biblioteca. Se instalaste o gerador, cria uma imagem, guarda o PNG e volta a abrir a galeria. A compatibilidade com controladores gráficos, vozes, modelos e políticas de isolamento varia entre sistemas.

## Direitos de autor

© 2026 André Pereira. Todos os direitos reservados. Consulta o aviso do Orchard AI em `licenses/Orchard-AI-LICENSE.txt`. As licenças de terceiros mantêm-se separadas.

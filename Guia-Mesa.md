# Mesa de agentes

[English](Guia-Mesa.en.md) · [Orchard AI 3.8.0](README.pt.md)

A Mesa liga fontes de texto, agentes e operações num circuito que podes testar por partes e repetir. Escolhe um projeto e abre **Mesa de agentes** na barra lateral. Usa **Guardar** para conservar o circuito no projeto ou [exporta um ficheiro JSON](#partilhar-um-circuito-em-json) para o partilhares.

Este guia segue os nomes da interface portuguesa. Podes mudar o idioma em **Definições → Geral → Idioma / Language**. Os circuitos que já guardaste mantêm os nomes e as instruções originais.

## Experimentar sem modelo nem Internet

1. Abre **Exemplos → Triagem de pedidos** e escolhe **Executar**.
2. O texto inicial contém «Urgente!». O bloco **É urgente?** envia o pedido pela saída **Sim** para **Prioridade alta**. No painel **Execução**, seleciona um passo para comparar a entrada e a saída.
3. No bloco **Pedido recebido**, substitui o texto por «Confirmar a entrega amanhã.» e volta a executar. Agora o pedido segue por **Não** para **Fila normal**. O outro ramo é ignorado.

Experimenta «Não é urgente.» Com **Sem negação direta**, o pedido segue para **Fila normal**. Muda a comparação para **Contém** e volta a executar. A mesma frase segue agora para **Prioridade alta** porque contém «urgente». [Compara as opções da condição](#escolher-uma-comparação).

![Circuito com uma condição, duas saídas e o resultado da execução](docs/images/mesa-condition.png)

*Triagem de pedidos. A condição escolhe o ramo e o painel mostra o resultado.*

## Trabalhar com dois agentes

1. Abre **Exemplos → Revisão por dois agentes**. Em **Pedido**, escreve «A Leonor envia o orçamento na segunda-feira.»
2. Seleciona **Inês**. Podes manter o modelo **Atual** ou escolher um modelo local para este agente. Clica em **Testar até aqui** para executar apenas a entrada e a Inês.
3. Escolhe **Executar**. A Inês procura a pessoa responsável e o Luís procura o dia. **Combinar** junta os dois textos. Confirma em **Conclusão** se obtiveste «Leonor» e «segunda-feira». Os modelos podem enganar-se.
4. Dá um nome ao circuito na barra superior e escolhe **Guardar**.

![O pedido alimenta a Inês e o Luís e as duas respostas seguem para Combinar e Conclusão](docs/images/mesa.png)

*Revisão por dois agentes. Cada agente recebe o mesmo pedido e desempenha uma função diferente.*

Para começar com uma proposta, usa **Criar com IA** e descreve as entradas, as tarefas e o resultado. O modelo local recebe o pedido e os tipos dos blocos que estão na Mesa. Os nomes, as instruções, o conteúdo dos blocos e as notas ficam de fora. Se o modelo devolver JSON inválido, o Orchard pode pedir-lhe uma vez que corrija o formato. Revê a proposta, sobretudo os caminhos e os endereços. **Abrir na Mesa** permite editar o circuito antes de o executar ou agendar.

Um agente também pode ter uma segunda tentativa para corrigir o formato. Por exemplo, se pedires apenas o nome e o modelo responder «Nome: Leonor», o Orchard pode pedir só o nome quando encontra esse valor na entrada. Confirma depois que o nome se manteve. Um pedido explícito para responder apenas em JSON ativa a verificação da sintaxe. A correção usa o mesmo modelo e a mesma entrada, sem repetir as leituras anteriores. Confirma os dados mesmo quando o formato estiver certo.

## Testar um circuito antes de o executar

1. Abre **Mesa de agentes → Testar → Verificar blocos** para localizar entradas em falta, ligações inválidas, ficheiros e modelos. Escolhe **Simular com amostras** para seguir o percurso offline com dados de exemplo. A simulação dispensa modelos, não consulta sites nem lê os ficheiros de origem e não concede permissões.
2. **Executar passo a passo** inicia uma execução real. Revê cada entrada e decide se queres continuar. Acrescenta **Aprovação** para exigir uma decisão tua mesmo numa execução normal. Sem confirmação, a execução para ao fim de cinco minutos. Um circuito com este bloco não pode ser agendado.
3. O **Supervisor** pede a um modelo local que avalie o texto segundo os teus critérios. Se o aceitar, passa a entrada original. Uma recusa interrompe a execução e surge como **Revisão recusada**. Revê a entrada e os critérios antes de voltares a executar. Usa **Aprovação** para decisões que queiras tomar pessoalmente.
4. **Testar → Execuções desta sessão** mantém excertos de até cinco execuções manuais até limpares a lista ou fechares a Mesa. Se algo falhar, podes corrigir o bloco e **Repetir a partir da falha** durante 15 minutos. O Orchard pode reutilizar leituras e respostas de agentes anteriores à falha. Repete as revisões e pede de novo os acessos. Inicia uma nova execução para atualizar os dados.

Abre o menu **Mesa de agentes** para aceder a **Modelos de circuito** e **Versões anteriores**. Os modelos são cópias independentes no projeto. Cada circuito mantém até 12 desenhos anteriores. Ao abrir uma versão, recebes um rascunho. Quando o guardas, aplicam-se as [mesmas regras de agendamento](#agendar-e-autorizar) que nas restantes edições. Estes registos incluem textos, definições dos blocos e anotações. Podes apagar modelos e limpar versões separadamente. Ao partilhar em JSON, só vai o desenho selecionado.

![A aprovação pausa o circuito para reveres a entrada antes de continuar](docs/images/mesa-approval.png)

Experimenta o [exemplo de aprovação offline](docs/examples/approval.json). Descarrega o JSON original e abre **Mesa de agentes → Importar JSON**. Executa o rascunho e aprova a data para veres **ENTREGA NA SEXTA-FEIRA**.

## Guardar e gerir circuitos

- **Guardar** atualiza o circuito no projeto selecionado. O ponto laranja indica alterações por guardar. Guarda antes de trocar de circuito.
- **Reabrir** — no canto superior esquerdo, clica em **Mesa de agentes** e escolhe o circuito pelo nome. A lista indica o número de blocos e o intervalo de cada agendamento. Se faltar um circuito, confirma o projeto.
- **Duplicar** abre uma cópia do desenho sem horário, autorizações ou resultados. Dá-lhe outro nome e guarda-a para conservar as duas versões.
- **Apagar** remove o circuito, o agendamento, as versões anteriores e o rascunho associado após confirmação.

![Lista de circuitos do projeto Pessoal com Triagem de pedidos selecionado e os botões Importar JSON e Exportar JSON](docs/images/mesa-json.png)

*O menu Mesa de agentes reúne os circuitos do projeto e as opções para os duplicar, importar e exportar.*

### Recuperar um desenho por terminar

A gravação automática começa desligada. Na paleta de blocos, escolhe **Auto. desligado → Ativar** para conservar um rascunho por projeto. Ao sair com alterações por guardar, escolhe **Manter rascunho e sair**. Quando reabrires a Mesa, escolhe **Recuperar** ou **Descartar**. Se a versão guardada tiver mudado, o Orchard abre o rascunho como cópia nova, sem horário, para proteger a versão mais recente. Usa **Guardar** para aplicar as alterações.

O rascunho contém o desenho, incluindo textos e notas. Não concede permissões nem altera o circuito guardado ou o agendamento. Os rascunhos ficam na base de dados local e beneficiam da mesma proteção opcional do cofre que os circuitos guardados. O restauro de uma cópia de segurança exclui estes rascunhos. Desativar a gravação automática apaga os rascunhos da Mesa de todos os projetos.

### Onde fica o JSON?

Ao escolheres **Guardar**, o Orchard grava o desenho em JSON na base de dados local `Orchard.sqlite`. Cada circuito tem uma linha na tabela `orchard_circuits`, associada ao projeto por `pid`. O campo `spec` contém a versão do formato (`version` igual a `1`) e o desenho (`graph`).

- `graph.nodes` guarda os identificadores, os tipos, os nomes, as posições e a configuração dos blocos. Inclui texto colado, instruções, referências a modelos, caminhos relativos e endereços que tenhas indicado.
- `graph.edges` guarda as ligações entre blocos. Cada uma tem uma origem (`from`), um destino (`to`) e uma saída (`port` com o valor `out`, `yes` ou `no`).
- Os campos opcionais `graph.groups` e `graph.notes` guardam grupos e notas com as respetivas cores. Não influenciam a execução.
- O nome do circuito, a revisão, o horário, os acessos agendados e o último resultado agendado ficam em campos separados.

**Guardar** não cria ficheiros na pasta do projeto. A base de dados fica na pasta de dados da tua conta.

| Sistema | Pasta que contém a base de dados |
| --- | --- |
| Mac | `~/Library/Application Support/Orchard AI` |
| Windows | `%LOCALAPPDATA%\Orchard AI` |
| Linux | `$XDG_DATA_HOME/orchard-ai` ou `~/.local/share/orchard-ai` |

O cofre opcional protege os circuitos guardados na base de dados. As [cópias de segurança do Orchard](Guia-Manutencao.md#guardar-uma-cópia) incluem os desenhos. Para migrar, leva também os ficheiros originais e prepara os modelos no destino. O restauro repõe os desenhos sem resultados nem autorizações. Volta a associar as pastas dos projetos e autoriza os horários que quiseres retomar.

### Partilhar um circuito em JSON

Para experimentar, abre [mesa-demo.json](docs/examples/mesa-demo.json) no GitHub e usa **Download raw file** para guardar o ficheiro. Segue os passos 3 e 4 abaixo e escolhe **Executar**. Deves ver «Olá, Orchard!» mesmo sem modelo ou Internet.

1. Abre o circuito que queres partilhar. Clica em **Mesa de agentes** no canto superior esquerdo e escolhe **Exportar JSON → Escolher destino**. O Orchard exporta o desenho atual, incluindo as alterações por guardar.
2. **O ficheiro fica em texto simples, mesmo com o cofre ativo.** Inclui o nome e o desenho com as configurações dos blocos, os nomes dos grupos e as notas. Revê estes dados, os caminhos relativos, os endereços, as instruções e os modelos indicados antes de o enviares. O ficheiro não inclui os documentos originais, os pesos dos modelos, as autorizações, o agendamento nem os resultados.
3. No projeto de destino, abre **Mesa de agentes → Importar JSON** e escolhe o ficheiro. Revê os blocos indicados e escolhe **Abrir cópia**. O circuito fica por guardar. O Orchard não o executa nem o agenda. A importação verifica os metadados locais e assinala os ficheiros e modelos em falta, sem ler o conteúdo. Podes corrigir os blocos assinalados no rascunho.
4. Adapta as referências aos ficheiros e modelos locais. Escolhe **Guardar** para manter a cópia e **Testar até aqui** para verificar um ramo de cada vez. Se quiseres agendá-la, autoriza o horário no relógio.

A Mesa importa as versões 1, 2 e 3 do formato `orchard-mesa`, até 2 MiB por ficheiro. A exportação escolhe a versão mais antiga compatível com todas as funções do desenho.

| Versão | Quando é usada |
| --- | --- |
| 1 | Blocos clássicos, incluindo a condição original **Contém**. |
| 2 | **Aprovação** ou **Supervisor** sem funcionalidades da versão 3. Requer o Orchard 3.7 ou posterior. |
| 3 | Grupos, notas ou qualquer condição diferente de **Contém**. Requer o Orchard 3.8 ou posterior. |

Os fluxos JSON do n8n têm um formato próprio. Abre o [exemplo do n8n](n8n-exemplo.json) no editor do próprio n8n.

<details>
<summary>Ver o JSON do circuito de exemplo</summary>

Também podes copiar o conteúdo abaixo para um ficheiro UTF-8 com a extensão `.json`.

```json
{
  "format": "orchard-mesa",
  "version": 1,
  "name": "Demo",
  "graph": {
    "nodes": [
      {"id": "a", "type": "text", "name": "Entrada", "x": 0, "y": 0, "config": {"text": "Olá, Orchard!"}},
      {"id": "b", "type": "output", "name": "Resultado", "x": 282, "y": 0, "config": {}}
    ],
    "edges": [{"from": "a", "to": "b", "port": "out"}]
  }
}
```

</details>

## Montar, navegar e rever

Escolhe o modo acima da paleta. **Avançado** é o modo inicial e mostra todos os blocos. **Simples** começa pelas entradas e liga cada bloco compatível que acrescentares pela paleta ao bloco selecionado ou ao último que adicionaste. Numa condição, escolhe **Sim** ou **Não** antes de acrescentar o bloco seguinte. Volta a selecionar a condição para montar o outro ramo. Muda para **Avançado** para usar **Código** ou **Juntar**.

- Clica num bloco da paleta ou arrasta-o para a grelha. Um duplo clique no fundo abre a pesquisa de blocos. Seleciona um bloco para o editar no painel lateral. Usa **Alargar painel** para ler textos longos. Abre **Como usar** para obter ajuda.
- Clica numa saída e depois numa entrada, ou arrasta o cabo entre as portas. Arrasta uma porta para um espaço vazio para escolher um bloco compatível. Usa **+** num cabo para inserir um passo. Passa o ponteiro pelos controlos do cabo ou usa Tab para chegar a **×** e desligar o cabo. Uma saída pode alimentar vários blocos. Para receber várias entradas, usa **Juntar**.
- Prime Shift enquanto clicas para juntar ou retirar blocos da seleção. Arrasta com Shift no fundo para selecionar uma área. Arrasta um bloco para mover a seleção. Mantém Alt ou Option premida ao arrastar para ignorar o alinhamento automático.
- Agrupa os blocos selecionados e escolhe um nome e uma cor. Arrasta o título do grupo para mover os blocos. Clica no título com Shift para os selecionar ou sem Shift para mudar o nome ou desagrupar. Cada bloco só pode pertencer a um grupo. Acrescenta notas de até 2 000 caracteres. Cada circuito admite 16 grupos e 32 notas.
- Arrasta o fundo para navegar. Usa a roda, a pinça ou os botões de zoom. A tecla **0** enquadra a Mesa. O minimapa aparece nos circuitos maiores ou quando parte do desenho fica fora da área visível. Clica ou arrasta no minimapa para navegar. **Organizar blocos** alinha as colunas de acordo com as ligações.

### Atalhos de teclado

Usa **⌘** no Mac ou **Ctrl** no Windows e no Linux. Fora dos campos de texto, combina essa tecla com **K** para procurar blocos, **A** para selecionar todos os blocos, **C** para copiar, **V** para colar, **D** para duplicar ou **G** para agrupar. A área de transferência da Mesa só dura esta sessão. A cópia inclui as ligações entre os blocos selecionados e os grupos selecionados na íntegra.

Usa Tab para chegar a uma porta ou bloco. As setas movem o bloco focado. Shift+Espaço junta-o ou retira-o da seleção. Enter abre a edição. Delete remove os blocos selecionados e os respetivos cabos.

Cada circuito admite 32 blocos e 64 ligações. As ligações não podem formar ciclos. Para executar o circuito completo, liga as entradas a pelo menos um **Resultado**. Os agentes são executados um de cada vez. **Parar** cancela os passos seguintes e descarta respostas tardias. Um pedido de rede já enviado pode chegar ao destino.

## Escolher os blocos

| Bloco | O que recebe e devolve |
| --- | --- |
| Texto | Uma entrada escrita ou colada, até 12 000 caracteres. |
| Projeto | Nome e instruções do projeto atual, sem ler as conversas. |
| Ficheiro | Um caminho relativo à pasta do projeto. Lê o primeiro excerto de texto de um formato compatível. |
| Site | Texto de uma página HTTPS pública. Requer Internet e não inicia sessão. |
| Agente | Função, nome e modelo local. Recebe até 12 000 caracteres e devolve texto. Não recebe ferramentas. |
| Função | Converte maiúsculas ou minúsculas, conta palavras ou linhas, ordena ou retira repetições, entre outras operações. |
| Código | Aplica uma expressão limitada, como `text.strip().replace('PT', 'Portugal')`. Não executa programas nem comandos de terminal. |
| Condição | Testa um texto ou número e encaminha a entrada original por Sim ou Não. |
| Juntar | Combina as entradas ativas pela ordem das ligações. |
| Aprovação | Espera uma decisão humana e só permite execução manual. |
| Supervisor | Verifica critérios com o modelo local. Uma recusa interrompe a execução. |
| Resultado | Mostra a saída na Mesa. É possível ter vários resultados. |

### Escolher uma comparação

As novas condições usam **Sem negação direta**. Esta opção procura uma palavra ou expressão completa e ignora negações diretas comuns em português e inglês. Basta uma ocorrência afirmativa para seguir por **Sim**. Testa frases ambíguas com amostras porque a regra não interpreta intenções.

Os circuitos antigos mantêm **Contém**, que procura um trecho em qualquer parte do texto. **Não contém** verifica a ausência desse trecho. **Texto igual a** compara o texto completo depois de retirar espaços no início e no fim. Todas as comparações de texto ignoram maiúsculas e minúsculas.

Para **>**, **≥**, **<** ou **≤**, cada lado da comparação tem de conter um único número. Por exemplo, `12,5` e `12.5` são ambos superiores a `10`. Retira unidades e separadores de milhares. Um valor numérico inválido interrompe o passo.

Seleciona a condição e escolhe **Só este bloco** para experimentar uma amostra sem executar os passos anteriores. Introduz o texto ou número e escolhe **Executar bloco**.

## Agendar e autorizar

A leitura de ficheiros e a consulta de sites exigem autorização em cada execução manual. Confirma os caminhos e os endereços. Cada site recebe o endereço pedido e o teu IP.

1. Guarda o circuito e clica no relógio. Escolhe um intervalo de 1, 6 ou 24 horas.
2. Clica em **Rever horário**. Confirma o projeto, as origens e a frequência antes de escolher **Autorizar**. A primeira execução tem lugar após o intervalo escolhido.
3. Volta ao relógio para consultar o próximo horário e o último resultado agendado, até 12 000 caracteres. Para suspender, escolhe **Sem agendamento → Rever horário**.

O Orchard tem de estar aberto, o computador acordado e o cofre desbloqueado. Para fechar a janela e manter as tarefas ativas, consulta **Automatizações → Segundo plano e notificações**. A Mesa não acorda o computador. O exemplo **Vigiar uma página** resume o conteúdo atual. Para comparar alterações ao longo do tempo, usa [Automatizações](Começar.md#automatizações-e-agendamentos).

Mudar o nome do circuito ou dos blocos, deslocá-los, agrupá-los ou editar notas mantém a autorização, a próxima execução, o histórico e o último resultado. Guardar alterações aos blocos, definições ou ligações que afetem a execução pausa o agendamento e limpa o resultado anterior e o histórico de execuções. Revê os acessos no relógio para o retomar.

Mudar a pasta do projeto ou acumular três falhas técnicas consecutivas também pausa o agendamento. Uma recusa do **Supervisor** termina essa execução e repõe o contador de falhas a zero. O horário continua ativo. O Centro de controlo regista a decisão em separado e exclui do resultado a entrada recusada e os comentários do modelo.

## LocalMaxxer opcional no Mac

O Orchard aceita o [LocalMaxxer 0.3.0 para Apple Silicon](https://github.com/LocalMaxxer/LocalMaxxer/releases/tag/v0.3.0) em **Conversa** e nos agentes de texto da Mesa. O motor e os modelos são instalados em separado. Podes continuar a usar MLX ou Ollama no Mac. No Windows e Linux, os agentes usam Ollama.

![Painel LocalMaxxer com modelos, espaço em disco e memória recomendada](docs/images/localmaxxer.png)

*Gestor de modelos no Mac. Compara o tamanho em disco com a memória recomendada antes de escolher.*

1. Volta à conversa pela seta no canto superior esquerdo. No seletor de modelos, abre **Gerir modelos → LocalMaxxer**.
2. Coloca a aplicação LocalMaxxer em `/Applications` ou `~/Applications`. Usa o gestor do LocalMaxxer para obter um modelo compatível. O Orchard reconhece o LFM2.5 8B-A1B Q4_K_M e quatro variantes do Qwen 4 35B-A3B.
3. Fecha o LocalMaxxer para libertar memória. No Orchard, escolhe **Atualizar lista → Rever acesso**. Confirma o caminho do motor e a pasta de modelos antes de escolher **Autorizar motor local**.
4. Seleciona o modelo em **Instalados → Usar** ou no bloco **Agente** da Mesa. Em **Desempenho e recursos** podes testar a velocidade e o tempo até à primeira resposta. A memória de pico pode aparecer sem valor.
5. Para revogar a autorização, volta ao separador **LocalMaxxer** e escolhe **Desativar**. Os modelos ficam no disco. Uma alteração ao motor, à biblioteca gráfica ou à pasta de modelos requer nova revisão.

O processo externo recebe o pedido e o contexto de texto aplicável, que pode incluir anexos, instruções e excertos da biblioteca. O motor pode escrever contadores de utilização na pasta do modelo. A ligação não ativa pesos auxiliares Turbo, controlo do computador, comandos de terminal ou edição de ficheiros pelo LocalMaxxer. Os modos **Programador** e **Agente** com ferramentas requerem outro modelo compatível. Na Mesa, **Site** e **Ficheiro** continuam sujeitos às permissões do Orchard.

O LFM pode inventar valores quando extrai informação de um documento. Compara a entrada e a saída antes de confiar em nomes, datas ou montantes. Sempre que a operação for exata e repetível, usa um bloco **Função** ou **Código**.

## Fiabilidade e recuperação de rascunhos

- **Automatizações → Pausar todas** interrompe os agentes e pausa os horários de todos os projetos, incluindo a Mesa e as regras do projeto. As conversas normais, a monitorização do computador e as cópias de segurança têm controlos próprios. Antecipar um lembrete por intervalo mantém a próxima hora prevista.
- **Retomar sessão** também recupera os rascunhos locais da Área de trabalho por projeto quando está ativo. A Mesa tem uma opção própria de [gravação automática](#recuperar-um-desenho-por-terminar). Guarda ou descarta alterações pendentes antes de mudar de idioma.
- Numa pesquisa direta ou pedido de terminal, os anexos ficam na caixa de mensagem. Se o resumo não tiver citações válidas, o Orchard tenta de novo com os mesmos excertos locais. Se continuar sem conseguir validar a síntese, mostra um excerto identificado.
- A Mesa verifica modelos e ficheiros necessários antes da execução. Na extração de campos simples, pode comparar valores literais com a entrada. Revê os resultados de tarefas abertas antes de os usar.

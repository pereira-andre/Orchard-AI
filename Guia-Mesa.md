# Mesa de agentes

[English](Guia-Mesa.en.md) · [Orchard AI 4.0.1](README.pt.md)

A Mesa liga textos, imagens, dados estruturados e agentes locais num circuito que podes testar por partes e repetir. Escolhe um projeto e abre **Mesa de agentes** na barra lateral. Usa **Guardar** para conservar o circuito no projeto ou [exporta um ficheiro JSON](#partilhar-um-circuito-em-json) para o partilhares.

Este guia segue os nomes da interface portuguesa. Podes mudar o idioma em **Definições → Geral → Idioma / Language**. Os circuitos que já guardaste mantêm os nomes e as instruções originais.

## Edição e recuperação de horários

Um comando por enviar fica fora de **Retomar sessão**, mesmo ao reabrir uma conversa do Programador. Se começar uma execução agendada durante a edição de um agente, mantém a ficha aberta e retoma a edição depois. Volta a rever qualquer autorização interrompida. Uma referência local distingue perfis com o mesmo nome.

- **Verificar** segue as ligações das imagens antes de executar. Em **Equipa**, abre o perfil indicado e revê a opção Visão.
- Uma pausa automática cria um aviso na Caixa do projeto. O horário conserva a frequência anterior e fica em pausa até voltares a aprovar. O Centro de controlo separa o estado atual do resultado anterior.
- Em **Gerir modelos**, procura os Qwen originais por Visão, Ferramentas ou Raciocínio.

## Experimentar sem modelo nem Internet

1. Abre **Exemplos → Triagem de pedidos** e escolhe **Executar**.
2. O texto inicial contém «Urgente!». O bloco **É urgente?** envia o pedido pela saída **Sim** para **Prioridade alta**. No painel **Execução**, seleciona um passo para comparar a entrada e a saída.
3. No bloco **Pedido recebido**, substitui o texto por «Confirmar a entrega amanhã.» e volta a executar. Agora o pedido segue por **Não** para **Fila normal**. O outro ramo é ignorado.

Experimenta «Não é urgente.» Com **Sem negação direta**, o pedido segue para **Fila normal**. Muda a comparação para **Contém** e volta a executar. A mesma frase segue agora para **Prioridade alta** porque contém «urgente». [Compara as opções da condição](#escolher-uma-comparação).

![Circuito com uma condição, duas saídas e o resultado da execução](docs/images/mesa-condition.png)

*Triagem de pedidos. A condição escolhe o ramo e o painel mostra o resultado.*

## Seguir um preço pelos cabos

1. Escolhe **Novo circuito** e **Avançado**. Liga **JSON → Extrair → Condição**. Acrescenta um **Resultado** a cada saída da condição. Também podes [importar o circuito de preços completo](#partilhar-um-circuito-em-json).
2. Em **JSON**, escreve `{"products":[{"price":12.5},{"price":8}]}`. Em **Extrair**, indica `products[0].price`. As posições da lista começam em zero. Também podes usar o caminho equivalente `products.0.price`.
3. Na **Condição**, escolhe **Maior que** e introduz `10`. Clica em **Executar**. O primeiro preço, `12.5`, segue por **Sim**. Muda o caminho para `products[1].price` para enviar `8` por **Não**. Cada ramo transporta o número original.

Abre **Cabos** no canto superior esquerdo da grelha para consultar a contagem por tipo. Escolhe um tipo para destacar os cabos correspondentes e prime **Esc** para fechar a legenda. Passa o ponteiro por uma porta ou usa Tab para ler o tipo. A cor pode mudar quando um passo identifica o tipo do valor, por exemplo após **Extrair**. O pontilhado assinala um ramo ignorado.

| Cabo | O que representa |
| --- | --- |
| Azul | Texto, incluindo respostas de agentes e excertos da biblioteca. |
| Verde | Números, como um preço ou uma contagem de palavras. |
| Laranja | Ficheiros, incluindo a saída de **Documento**. |
| Roxo | Imagens. Liga **Imagem** diretamente a um agente com um modelo com visão. |
| Amarelo | Uma decisão ou o ramo escolhido por **Condição**. |
| Branco no tema escuro, cinzento azulado no tema claro | JSON, incluindo listas e objetos. |

![A legenda Cabos mostra os tipos num circuito que extrai uma lista, transforma os elementos e cria um documento](docs/images/mesa-data.png)

Abre **Exemplos → Relatório de entregas** para seguir uma lista por **JSON → Extrair → Repetir → Documento → Resultado**. Escolhe **Testar → Simular com amostras** para confirmar as paragens numeradas de Lisboa ao Porto. Para gerar o PDF, clica em **Executar**, revê os acessos e abre **Caixa → Guia de entrega.pdf**.

## Trabalhar com dois agentes

1. Abre **Exemplos → Revisão por dois agentes**. Em **Pedido**, escreve «A Leonor envia o orçamento na segunda-feira.»
2. Seleciona **Inês**. Podes manter o modelo **Atual** ou escolher um modelo local para este agente. Clica em **Testar até aqui** para executar apenas a entrada e a Inês.
3. Escolhe **Executar**. A Inês procura a pessoa responsável e o Luís procura o dia. **Combinar** junta os dois textos. Confirma em **Conclusão** se obtiveste «Leonor» e «segunda-feira». Os modelos podem enganar-se.
4. Dá um nome ao circuito na barra superior e escolhe **Guardar**.

![O pedido alimenta a Inês e o Luís e as duas respostas seguem para Combinar e Conclusão](docs/images/mesa.png)

*Revisão por dois agentes. Cada agente recebe o mesmo pedido e desempenha uma função diferente.*

Para começar com uma proposta, usa **Criar com IA** e descreve as entradas, as tarefas e o resultado. O modelo local recebe o pedido e os tipos dos blocos que estão na Mesa. Os nomes, as instruções, o conteúdo dos blocos e as notas ficam de fora. Se o modelo devolver JSON inválido, o Orchard pode pedir-lhe uma vez que corrija o formato. Revê a proposta, sobretudo os caminhos e os endereços. **Abrir na Mesa** permite editar o circuito antes de o executar ou agendar.

Um agente também pode ter uma segunda tentativa para corrigir o formato. Por exemplo, se pedires apenas o nome e o modelo responder «Nome: Leonor», o Orchard pode pedir só o nome quando encontra esse valor na entrada. Confirma depois que o nome se manteve. Um pedido explícito para responder apenas em JSON ativa a verificação da sintaxe. A correção usa o mesmo modelo e a mesma entrada, sem repetir as leituras anteriores. Confirma os dados mesmo quando o formato estiver certo.

## Criar uma equipa reutilizável

Um bloco **Agente** pode usar instruções próprias ou ficar ligado a um perfil guardado. O perfil define o nome, a função, as instruções, o modelo local e os projetos autorizados. Continua disponível quando fechas a Mesa. O circuito só chama o agente quando o bloco recebe uma entrada.

1. Abre **Equipa** na paleta. Se já tiveres perfis, escolhe **Novo agente**. Seleciona a **Marta** para pesquisa ou **Começar do zero**. Ajusta a função e as instruções. Mantém **Atual** para usar o modelo ativo ou escolhe um modelo instalado.
2. Abre **Projetos e limites**. Escolhe os projetos onde a Marta pode trabalhar. Seleciona **Rever e guardar**, confirma os acessos propostos e escolhe **Guardar perfil**. Cria um segundo agente a partir da sugestão **Sofia** para supervisão.
3. Escolhe **Equipa → Criar circuito**. Seleciona primeiro a Marta e depois a Sofia. Ativa **Último agente como supervisor**. Em **Entrada inicial**, escreve «A encomenda contém três artigos. Dois já foram enviados.» Escolhe **Abrir na Mesa** para veres **Texto → Marta → Sofia → Resultado**.
4. Escolhe **Executar** e revê os agentes, os modelos e as permissões. A Marta trata a informação da encomenda. A Sofia deixa passar a resposta da Marta sem alterações ou interrompe a execução. Escolhe **Guardar** para manter o desenho. Também podes criar uma sequência de até 30 agentes sem supervisor. Cada agente recebe a resposta anterior.

![Perfis da equipa na Mesa com as respetivas funções e modelos locais](docs/images/mesa-team.png)

Clica na inicial de um agente na paleta ou arrasta-a para o desenho. Para ligar um bloco **Agente** ou **Supervisor** existente, seleciona **Escolher agente** nas opções do bloco. A **Tarefa adicional neste bloco** aplica-se apenas a esse passo. **Trocar** muda a ligação. **Desligar** repõe as opções próprias do bloco. Confirma a função e o modelo antes de executar.

### Controlar acessos e memória

As três opções começam desligadas. Ativa apenas as que o agente precisar.

| Opção do perfil | Efeito |
| --- | --- |
| Memória | Conserva os últimos 2 000 caracteres do resultado mais recente do agente em cada projeto. No supervisor, o resultado é a entrada aceite. As chamadas seguintes da mesma execução já podem usar o novo valor. O Orchard só o guarda se toda a execução terminar com sucesso. |
| Biblioteca | Usa a entrada do bloco para pesquisar na biblioteca do projeto atual. O modelo recebe excertos de até dois resultados. |
| Visão | Permite que um **Agente** receba uma imagem ligada ao bloco. Escolhe um modelo com visão. |

Os limites iniciais são 12 000 caracteres de entrada e quatro chamadas por execução. Podes escolher entre 1 e 12 000 caracteres e entre 1 e 32 chamadas. As várias utilizações do mesmo agente, incluindo em subcircuitos e correções de formato, contam para o limite de chamadas. A entrada, a memória e as fontes em conjunto têm de caber em 12 000 caracteres. Os agentes trabalham um de cada vez e não podem executar comandos.

Em **Equipa**, abre **Memória** junto ao agente para ler ou apagar o valor do projeto atual. Outros circuitos do mesmo projeto podem usá-lo através desse perfil. O bloco **Memória** tem chaves próprias por projeto. Desativar a memória do perfil apaga todos os valores desse agente. Retirar um projeto do perfil apaga apenas o valor desse projeto.

A equipa permite até 64 perfis. Escolhe **Equipa → Todos os projetos** para editar qualquer perfil, mesmo que o projeto onde foi criado já tenha sido apagado. Um perfil sem projetos precisa de nova autorização para funcionar. Apagar o perfil também elimina a sua memória e deixa os blocos a aguardar outro agente.

## Testar um circuito antes de o executar

1. Abre **Mesa de agentes → Testar → Verificar blocos** para localizar entradas em falta, ligações inválidas, ficheiros e modelos. Escolhe **Simular com amostras** para seguir o percurso offline com dados de exemplo. A simulação usa amostras, salta as esperas e dispensa modelos e sites. Deixa intactos os ficheiros do projeto, os valores guardados, as permissões e a caixa da Mesa.
2. **Executar passo a passo** inicia uma execução real. Revê cada entrada e decide se queres continuar. Acrescenta **Aprovação** para exigir uma decisão tua mesmo numa execução normal. Sem confirmação, a execução para ao fim de cinco minutos. Um circuito com este bloco não pode ser agendado.
3. O **Supervisor** pede a um modelo local que avalie o texto segundo os teus critérios. Se o aceitar, passa a entrada original. Uma recusa interrompe a execução e surge como **Revisão recusada**. Revê a entrada e os critérios antes de voltares a executar. Usa **Aprovação** para decisões que queiras tomar pessoalmente.
4. **Testar → Execuções desta sessão** mantém excertos de até cinco execuções manuais até limpares a lista ou fechares a Mesa. Quando **Repetir a partir da falha** estiver disponível, tens 15 minutos para corrigir o bloco e tentar de novo. O Orchard pode reutilizar leituras e respostas de agentes. Repete as revisões e pede de novo os acessos. Inicia uma nova execução para circuitos com perfis de equipa, **Memória**, **Comparar**, **Base de dados**, **Espera**, **Imagem**, **Biblioteca**, **Notificação**, **Documento** ou **Subcircuito**.

Abre o menu **Mesa de agentes** para aceder a **Modelos de circuito** e **Versões anteriores**. Os modelos são cópias independentes no projeto. Cada circuito mantém até 12 desenhos anteriores. Ao abrir uma versão, recebes um rascunho. Quando o guardas, aplicam-se as [mesmas regras de agendamento](#agendar-e-autorizar) que nas restantes edições. Estes registos incluem textos, definições dos blocos e anotações. Podes apagar modelos e limpar versões separadamente. Ao partilhar em JSON, só vai o desenho selecionado. Os modelos de circuito e as versões anteriores mantêm as ligações aos perfis atuais. Não preservam instruções antigas nem recuperam perfis apagados.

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
- Os blocos ligados à equipa guardam um identificador de perfil local. Os perfis, os acessos aos projetos e a memória individual ficam separados do desenho, na mesma base de dados.

**Guardar** não cria ficheiros na pasta do projeto. A base de dados fica na pasta de dados da tua conta.

| Sistema | Pasta que contém a base de dados |
| --- | --- |
| Mac | `~/Library/Application Support/Orchard AI` |
| Windows | `%LOCALAPPDATA%\Orchard AI` |
| Linux | `$XDG_DATA_HOME/orchard-ai` ou `~/.local/share/orchard-ai` |

O cofre opcional protege os circuitos guardados na base de dados. As [cópias de segurança do Orchard](Guia-Manutencao.md#guardar-uma-cópia) incluem os desenhos. Para migrar, leva também os ficheiros originais e prepara os modelos no destino. O restauro repõe os desenhos sem resultados nem autorizações. Volta a associar as pastas dos projetos e autoriza os horários que quiseres retomar. O restauro portátil deixa de fora os perfis da equipa, os acessos dos agentes aos projetos e a memória individual. Volta a criar os perfis e a ligá-los aos blocos.

### Partilhar um circuito em JSON

Para experimentar, abre [mesa-demo.json](docs/examples/mesa-demo.json) no GitHub e usa **Download raw file** para guardar o ficheiro. Segue os passos 3 e 4 abaixo e escolhe **Executar**. Deves ver «Olá, Orchard!» mesmo sem modelo ou Internet.

1. Abre o circuito que queres partilhar. Clica em **Mesa de agentes** no canto superior esquerdo e escolhe **Exportar JSON → Escolher destino**. O Orchard exporta o desenho atual, incluindo as alterações por guardar.
2. **O ficheiro fica em texto simples, mesmo com o cofre ativo.** Inclui o nome e o desenho com as configurações dos blocos, os nomes dos grupos e as notas. Revê estes dados, os caminhos relativos, os endereços, as instruções e os modelos indicados antes de o enviares. Um **Subcircuito** inclui uma cópia do desenho interno. Revê também essa cópia. Ficam de fora os documentos originais, os pesos dos modelos, as autorizações, os horários, os resultados, as entregas da caixa e os valores guardados no projeto. O Orchard substitui os identificadores dos perfis por `unbound`, mesmo nos desenhos internos. Os nomes dos blocos e as tarefas adicionais continuam visíveis. As instruções do perfil, as ferramentas e a memória individual ficam de fora.
3. No projeto de destino, abre **Mesa de agentes → Importar JSON** e escolhe o ficheiro. Revê os blocos indicados e escolhe **Abrir cópia**. O circuito fica por guardar. O Orchard não o executa nem o agenda. A importação verifica os metadados locais e assinala os ficheiros e modelos em falta, sem ler o conteúdo. Podes corrigir os blocos assinalados no rascunho.
4. Adapta as referências aos ficheiros e modelos locais. Escolhe **Guardar** para manter a cópia e **Testar até aqui** para verificar um ramo de cada vez. Se quiseres agendá-la, autoriza o horário no relógio. Se faltar uma ligação à equipa, seleciona o bloco e escolhe **Trocar**. Se houver ligações num subcircuito, abre **Ligações à equipa**, escolhe um perfil local para cada agente e seleciona **Aplicar**. A correção afeta apenas a cópia incorporada e mantém o circuito original intacto.

A Mesa importa as versões 1 a 5 do formato `orchard-mesa`, até 2 MiB por ficheiro. A exportação escolhe a versão mais antiga compatível com todas as funções do desenho.

| Versão | Quando é usada |
| --- | --- |
| 1 | Blocos clássicos, incluindo a condição original **Contém**. |
| 2 | **Aprovação** ou **Supervisor** sem funcionalidades de versões posteriores. Requer o Orchard 3.7 ou posterior. |
| 3 | Grupos, notas ou comparações de texto e números da 3.8, sem funcionalidades posteriores. Requer o Orchard 3.8 ou posterior. |
| 4 | Os blocos e as regras para relatórios de comparação da 3.9, incluindo **JSON**, **Extrair**, **Memória** e **Subcircuito**. Requer o Orchard 3.9 ou posterior. |
| 5 | Ligação a um perfil de equipa num bloco ou desenho interno, incluindo as ligações por substituir. Requer o Orchard 4.0 ou posterior. |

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

<details>
<summary>Ver o circuito de preços em JSON v4 do Orchard</summary>

Guarda o código abaixo em `preco.json` com codificação UTF-8. Escolhe **Mesa de agentes → Importar JSON → Abrir cópia**. Seleciona **Executar** e confirma que aparece `12.5` em **Acima do limite**.

```json
{
  "format": "orchard-mesa",
  "version": 4,
  "name": "Verificar o primeiro preço",
  "graph": {
    "nodes": [
      {"id": "source", "type": "json", "name": "Preços", "x": 0, "y": 0, "config": {"value": "{\"products\":[{\"price\":12.5},{\"price\":8}]}"}},
      {"id": "pick", "type": "extract", "name": "Primeiro preço", "x": 282, "y": 0, "config": {"path": "products[0].price"}},
      {"id": "check", "type": "condition", "name": "Acima de 10?", "x": 564, "y": 0, "config": {"op": "gt", "contains": "10"}},
      {"id": "high", "type": "output", "name": "Acima do limite", "x": 846, "y": -86, "config": {}},
      {"id": "low", "type": "output", "name": "Dentro do limite", "x": 846, "y": 86, "config": {}}
    ],
    "edges": [
      {"from": "source", "to": "pick", "port": "out"},
      {"from": "pick", "to": "check", "port": "out"},
      {"from": "check", "to": "high", "port": "yes"},
      {"from": "check", "to": "low", "port": "no"}
    ]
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

### Encontrar um bloco e inspecionar um cabo

Escolhe a lupa ao lado de **Cabos** ou prime **/** com o foco na grelha. Pesquisa por nome ou tipo e prime Enter para ir até um bloco que já esteja no circuito. Para acrescentar um bloco novo, usa a pesquisa da paleta.

Durante uma execução manual ou após uma simulação, clica num cabo ou abre **Inspecionar**. Usa a lista e as setas para mudar de ligação. Podes ver o tipo de dados, o estado do passo de destino e até 2 000 caracteres da saída concluída. As imagens mostram uma descrição. Os ramos ignorados ficam sem pré-visualização. Usa **Centrar no cabo** para localizar a ligação na grelha. Prime Esc no inspetor para o fechar.

Em circuitos com sete ou mais blocos, os resultados aparecem por cima da grelha por predefinição. Ao abrir o painel, manténs a escala e a posição do desenho. Desloca o conteúdo para ver os restantes passos. Usa o alfinete para fixar ou soltar o painel, a moldura para o alargar e **×** para o fechar. O botão de estado volta a mostrar os resultados.

![Inspeção do itinerário entre Preparar percurso e Lista de expedição com os resultados sobre a grelha](docs/images/mesa-overview.png)

### Atalhos de teclado

Usa **⌘** no Mac ou **Ctrl** no Windows e no Linux. Fora dos campos de texto, combina essa tecla com **K** para procurar blocos, **A** para selecionar todos os blocos, **C** para copiar, **V** para colar, **D** para duplicar ou **G** para agrupar. A área de transferência da Mesa só dura esta sessão. A cópia inclui as ligações entre os blocos selecionados e os grupos selecionados na íntegra.

Usa Tab para chegar a uma porta ou bloco. As setas movem o bloco focado. Shift+Espaço junta-o ou retira-o da seleção. Enter abre a edição. Delete remove os blocos selecionados e os respetivos cabos.

Cada circuito admite 32 blocos e 64 ligações. As ligações não podem formar ciclos. Para executar o circuito completo, liga as entradas a pelo menos um **Resultado**. Os agentes são executados um de cada vez. **Parar** cancela os passos seguintes e descarta respostas tardias. Um pedido de rede já enviado pode chegar ao destino.

## Escolher os blocos

| Bloco | O que recebe e devolve |
| --- | --- |
| Texto | Uma entrada escrita ou colada, até 12 000 caracteres. |
| Número | Um número inteiro ou decimal sem unidades nem separadores de milhares. |
| Decisão | Um valor fixo, `true` ou `false`. Para criar dois ramos, liga uma **Condição**, escolhe **Texto igual a** e introduz `true`. |
| JSON | Valida até 12 000 caracteres de dados estruturados. Usa nomes de campos distintos. |
| Extrair | Lê um campo ou elemento de uma lista JSON pelo caminho indicado. Um campo ou índice inexistente interrompe o passo. |
| Imagem | Escolhe um PNG ou JPEG até 8 MiB com um caminho relativo à pasta do projeto. Se falhar a leitura, experimenta uma imagem mais pequena. |
| Projeto | Nome e instruções do projeto atual, sem ler as conversas. |
| Ficheiro | Um caminho relativo à pasta do projeto. Lê o primeiro excerto de texto de um formato compatível. |
| Site | Texto de uma página HTTPS pública. Requer Internet e não inicia sessão. |
| Agente | Define a função, o nome e o modelo local ou [liga um perfil de equipa](#criar-uma-equipa-reutilizável). Recebe até 12 000 caracteres e devolve texto. |
| Função | Converte maiúsculas ou minúsculas, conta palavras ou linhas, ordena ou retira repetições, entre outras operações. |
| Código | Aplica uma expressão limitada, como `text.strip().replace('PT', 'Portugal')`. Não executa programas nem comandos de terminal. |
| Condição | Testa um texto ou número e encaminha a entrada original por Sim ou Não. |
| Juntar | Combina as entradas ativas pela ordem das ligações. |
| Variável | Guarda, recupera ou formata um valor durante a execução. |
| Repetir | Transforma cada linha ou cada valor simples de uma lista JSON, até ao limite de elementos definido. |
| Memória | Associa um valor a uma chave para o usar em execuções futuras no projeto. |
| Comparar | Descreve a primeira diferença em relação a um valor anterior ou a uma referência fixa. |
| Base de dados | Guarda, lê ou apaga um registo por tabela e chave. Também pode listar as chaves de uma tabela em JSON. |
| Biblioteca | Usa a entrada como pesquisa. Escolhe um limite de 1 a 10 excertos. Cada resultado identifica o documento do projeto e a página ou passagem. |
| Espera | Aguarda por tempo definido, por um sinal manual ou por um alerta das automatizações do projeto. |
| Notificação | Deixa um aviso com título na caixa da Mesa do projeto. |
| Documento | Cria um PDF, um ficheiro Markdown ou um livro de Excel a partir de texto. |
| Subcircuito | Executa um desenho guardado como um único passo com a entrada atual. |
| Aprovação | Espera uma decisão humana e só permite execução manual. |
| Supervisor | Verifica a entrada com um modelo local e os teus critérios ou um perfil de equipa. Uma recusa interrompe a execução. |
| Resultado | Mostra a saída na Mesa. É possível ter vários resultados. |

### Escolher uma comparação

As novas condições usam **Sem negação direta**. Esta opção procura uma palavra ou expressão completa e ignora negações diretas comuns em português e inglês. Basta uma ocorrência afirmativa para seguir por **Sim**. Testa frases ambíguas com amostras porque a regra não interpreta intenções.

Os circuitos antigos mantêm **Contém**, que procura um trecho em qualquer parte do texto. **Não contém** verifica a ausência desse trecho. **Texto igual a** compara o texto completo depois de retirar espaços no início e no fim. Todas as comparações de texto ignoram maiúsculas e minúsculas.

Para **>**, **≥**, **<** ou **≤**, cada lado da comparação tem de conter um único número. Por exemplo, `12,5` e `12.5` são ambos superiores a `10`. Retira unidades e separadores de milhares. Um valor numérico inválido interrompe o passo.

Depois de **Comparar**, escolhe **Comparar · Alterado**, **Comparar · Sem alterações** ou **Comparar · Primeiro valor**. Estas regras leem apenas a primeira linha do relatório em português ou inglês. Dispensam o texto de pesquisa. Abre **Exemplos → Detetar alterações** e muda a entrada entre execuções para acionar uma notificação.

Seleciona a condição e escolhe **Só este bloco** para experimentar uma amostra sem executar os passos anteriores. Introduz o texto ou número e escolhe **Executar bloco**.

### Transformar uma lista e reutilizar um valor

- Liga **Texto → Repetir → Resultado**. Escreve duas linhas, `pera` e `maçã`. Escolhe **Formatar cada item** e introduz `{{index}}. {{item}}`. O resultado tem duas linhas, `1. pera` e `2. maçã`. Também podes aparar os espaços ou mudar entre maiúsculas e minúsculas. Uma lista JSON de valores simples produz uma lista JSON de textos.
- **Repetir** aceita até 10 elementos por omissão. Escolhe um limite de 1 a 100. Uma lista que ultrapasse o limite interrompe o passo. A operação escolhida aplica-se uma vez a cada elemento.
- Para manter o texto original ao lado da contagem, liga **Texto → Variável → Função → Variável → Resultado**. Na primeira **Variável**, escolhe **Definir** e indica a chave `original`. Em **Função**, seleciona **Contar palavras**. Na segunda **Variável**, escolhe **Inserir em texto** e introduz `{{original}} ({{input}} palavras)`. Define cada chave num passo anterior do mesmo percurso. A entrada atual está sempre disponível em `{{input}}`. As variáveis desaparecem no fim da execução.

### Recordar e comparar entre execuções

Liga **Texto → Comparar → Resultado**. Compara com o valor anterior sob uma chave nova, como `preco-teste`. Introduz `12`, executa duas vezes, muda a entrada para `15` e volta a executar. Revê o acesso pedido de cada vez. Deves obter **Primeiro valor**, **Sem alterações** e **Alterado**, por esta ordem. O relatório indica a linha e a coluna da primeira diferença e mostra excertos curtos. A comparação com uma referência fixa dispensa valores guardados.

| Operação | O que recebe o bloco seguinte |
| --- | --- |
| Memória · guardar | A entrada, que passa a ser o novo valor. |
| Memória · ler | O valor guardado ou, se a chave ainda não existir, a entrada. |
| Memória · ler e atualizar | O valor anterior ou a entrada no primeiro uso. A entrada passa a ser o novo valor. |
| Base de dados · guardar ou apagar | A entrada. Guardar substitui um registo com a mesma tabela e chave. |
| Base de dados · ler ou listar | O valor da chave ou uma lista JSON ordenada das chaves dessa tabela. A leitura de uma chave inexistente interrompe a execução. |

**Dados** mostra os registos de memória, comparação e base de dados. Abre um registo para consultar o valor. Podes apagar um registo ou limpar os registos do projeto após confirmação. Os circuitos de um projeto partilham estes dados. Usa chaves diferentes para tarefas independentes. As chaves de memória e de comparação são separadas. Na base de dados, cada chave pertence a uma tabela.

Os blocos seguintes veem as alterações feitas nos passos anteriores. O Orchard só as grava quando a execução termina com sucesso. Cada projeto admite 256 registos e 2 MiB de valores, até 48 000 caracteres por valor. O cofre opcional protege estes registos. Os desenhos exportados excluem estes registos e as entregas da **Caixa**. O restauro de uma cópia de segurança também os deixa de fora. Guarda os ficheiros importantes à parte antes de migrar.

### Aguardar um evento e entregar um documento

**Espera** aceita de 1 a 300 segundos. No temporizador, a execução retoma após esse intervalo. Para eventos, o intervalo define o prazo para um sinal manual com nome ou para o próximo alerta das automatizações deste projeto. O sinal manual exige uma execução manual. O alerta permite avançar sem transmitir o conteúdo da mensagem. O bloco seguinte recebe a entrada da **Espera**.

Experimenta **Texto → Documento → Notificação → Resultado**. Para Excel, cola linhas com um cabeçalho e separa as colunas com tabulações. Escolhe um nome de documento sem pastas e dá um título à notificação. Executa o circuito e revê os acessos. Abre a **Caixa**, seleciona o documento e escolhe **Guardar como…** para gravar uma cópia no disco. As cópias fora do Orchard ficam sujeitas às permissões do destino.

No fim de uma execução bem-sucedida, a caixa recebe os documentos e os avisos. Cada pré-visualização tem até 1 000 caracteres. Os avisos do sistema são genéricos e seguem a preferência em **Automatizações → Segundo plano e notificações**. Cada execução admite até 30 entregas e 4 MiB de ficheiros. A caixa do projeto mantém os itens mais recentes até 30 entradas ou 16 MiB. Guarda os ficheiros importantes antes de as entregas mais antigas saírem da caixa.

### Reutilizar um circuito guardado

1. Guarda um circuito **Texto → Função → Resultado** com a operação **Maiúsculas** em **Função**.
2. Noutro circuito, liga **Texto → Subcircuito → Resultado**. Em **Subcircuito**, escolhe o desenho guardado. Escreve `pera` no bloco de texto exterior e executa. Deves obter `PERA`.
3. O bloco conserva uma cópia do desenho. O Orchard limpa o valor de **Texto** substituído antes de guardar ou exportar a cópia. Usa **Ver passos** para rever as origens e as ações internas antes de autorizar o acesso.

#### Atualizar uma cópia incorporada

Muda a função no original para **Minúsculas** e guarda. Volta a abrir o circuito principal, seleciona **Subcircuito** e escolhe **Comparar versões**. O Orchard procura neste projeto um desenho guardado com o mesmo nome. Se mudaste o nome do original, usa **Trocar circuito** para o selecionar. Se houver várias opções com o mesmo nome, escolhe a que queres comparar.

Revê lado a lado a cópia e a versão guardada. A comparação verifica os nomes dos blocos, as configurações, a ordem e as ligações. Ignora a entrada substituída, as posições, os grupos e as notas. Escolhe **Manter cópia** ou **Atualizar cópia**. Se a origem mudar durante a revisão, volta a comparar. Podes desfazer a atualização antes de guardar. Guardar uma alteração funcional pausa o agendamento ativo para revisão.

![Os formatos de lista da cópia e da versão guardada antes de atualizar o subcircuito](docs/images/mesa-update.png)


O subcircuito recebe a entrada exterior no lugar da sua única origem **Texto**. Pode ter outras origens de tipos diferentes. Uma linha vazia separa os vários resultados ativos. Cada subcircuito tem as suas próprias variáveis e partilha os dados persistentes do projeto. Podes usar até três níveis de subcircuitos, com 128 blocos no total, incluindo os do circuito exterior, e até 256 000 caracteres por desenho incorporado. Um bloco **Aprovação** ou um sinal manual no interior também impede o agendamento do circuito exterior.

## Agendar e autorizar

Nas execuções manuais, revê os acessos a ficheiros, imagens, sites, documentos da biblioteca, dados do projeto, alertas das automatizações e entregas na caixa, incluindo os passos dos subcircuitos. Confirma caminhos, endereços, chaves e tabelas antes de autorizar. Cada site recebe o endereço pedido e o teu IP. Nos agentes ligados à equipa, confirma o modelo em uso, as ferramentas, a memória e os limites de cada perfil.

1. Guarda o circuito e clica no relógio. Escolhe um intervalo de 1, 6 ou 24 horas.
2. Clica em **Rever horário**. Confirma o projeto, as origens e a frequência antes de escolher **Autorizar**. A primeira execução tem lugar após o intervalo escolhido.
3. Volta ao relógio para consultar o próximo horário e o último resultado agendado, até 12 000 caracteres. Para suspender, escolhe **Sem agendamento → Rever horário**.

O Orchard tem de estar aberto, o computador acordado e o cofre desbloqueado. Para fechar a janela e manter as tarefas ativas, consulta **Automatizações → Segundo plano e notificações**. A Mesa não acorda o computador. O exemplo **Vigiar uma página** resume o conteúdo atual. Para acompanhar alterações, acrescenta **Comparar** com o valor anterior ou usa [Automatizações](Começar.md#automatizações-e-agendamentos).

Mudar o nome do circuito ou dos blocos, deslocá-los, agrupá-los ou editar notas mantém a autorização, a próxima execução, o histórico e o último resultado. Guardar alterações aos blocos, definições ou ligações que afetem a execução pausa o agendamento e limpa o resultado anterior e o histórico de execuções. Revê os acessos no relógio para o retomar.

Cada bloco ligado usa o perfil atual, mesmo num subcircuito guardado. Se editares um perfil ou mudares o modelo usado por um perfil com a opção **Atual**, revê o agendamento. Se a autorização já não corresponder na próxima verificação agendada, o Orchard pausa o circuito antes de o executar.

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

# Mesa de agentes

[English](Guia-Mesa.en.md) · [Orchard AI 3.7.0](README.pt.md)

A Mesa liga fontes de texto, agentes e operações num circuito que podes testar por partes e repetir. Escolhe um projeto e abre **Mesa de agentes** na barra lateral. Usa **Guardar** para conservar o circuito no projeto ou [exporta um ficheiro JSON](#partilhar-um-circuito-em-json) para o partilhares.

Este guia segue os nomes da interface portuguesa. Podes mudar o idioma em **Definições → Geral → Idioma / Language**. Os circuitos que já guardaste mantêm os nomes e as instruções originais.

## Experimentar sem modelo nem Internet

1. Abre **Exemplos → Triagem de pedidos** e escolhe **Executar**.
2. O texto inicial contém «Urgente!». O bloco **É urgente?** envia o pedido pela saída **Sim** para **Prioridade alta**. No painel **Execução**, seleciona um passo para comparar a entrada e a saída.
3. No bloco **Pedido recebido**, substitui o texto por «Confirmar a entrega amanhã.» e volta a executar. Agora o pedido segue por **Não** para **Fila normal**. O outro ramo é ignorado.

A condição procura o termo em qualquer parte do texto. «Não é urgente» também contém «urgente». Experimenta **Organizar texto** se quiseres remover repetições, ordenar linhas e formatar uma lista.

![Circuito com uma condição, duas saídas e o resultado da execução](docs/images/mesa-condition.png)

*Triagem de pedidos. A condição escolhe o ramo e o painel mostra o resultado.*

## Trabalhar com dois agentes

1. Abre **Exemplos → Revisão por dois agentes**. Em **Pedido**, escreve «A Leonor envia o orçamento na segunda-feira.»
2. Seleciona **Inês**. Podes manter o modelo **Atual** ou escolher um modelo local para este agente. Clica em **Testar até aqui** para executar apenas a entrada e a Inês.
3. Escolhe **Executar**. A Inês procura a pessoa responsável e o Luís procura o dia. **Combinar** junta os dois textos. Confirma em **Conclusão** se obtiveste «Leonor» e «segunda-feira». Os modelos podem enganar-se.
4. Dá um nome ao circuito na barra superior e escolhe **Guardar**.

![O pedido alimenta a Inês e o Luís e as duas respostas seguem para Combinar e Conclusão](docs/images/mesa.png)

*Revisão por dois agentes. Cada agente recebe o mesmo pedido e desempenha uma função diferente.*

Para começar com uma proposta, usa **Criar com IA** e descreve as entradas, as tarefas e o resultado. O modelo local recebe o pedido e os tipos dos blocos que estão na Mesa. Os nomes, as instruções e o conteúdo desses blocos ficam de fora. Revê a proposta, sobretudo os caminhos e os endereços. **Abrir na Mesa** permite editar o circuito antes de o executar ou agendar. Se o modelo tiver dificuldade, experimenta um pedido mais curto.

## Testar um circuito antes de o executar

1. Abre **Mesa de agentes → Testar → Verificar blocos** para localizar entradas em falta, ligações inválidas, ficheiros e modelos. Escolhe **Simular com amostras** para seguir o percurso offline com dados de exemplo. A simulação dispensa modelos, não consulta sites nem lê os ficheiros de origem e não concede permissões.
2. **Executar passo a passo** inicia uma execução real. Revê cada entrada e decide se queres continuar. Acrescenta **Aprovação** para exigir uma decisão tua mesmo numa execução normal. Sem confirmação, a execução para ao fim de cinco minutos. Um circuito com este bloco não pode ser agendado.
3. O **Supervisor** pede a um modelo local que avalie o texto segundo os teus critérios. Se o aceitar, passa a entrada original. O modelo pode enganar-se. Usa **Aprovação** para decisões que queiras tomar pessoalmente.
4. **Testar → Execuções desta sessão** mantém excertos de até cinco execuções manuais até limpares a lista ou fechares a Mesa. Se algo falhar, podes corrigir o bloco e **Repetir a partir da falha** durante 15 minutos. O Orchard pode reutilizar leituras e respostas de agentes anteriores à falha. Repete as revisões e pede de novo os acessos. Inicia uma nova execução para atualizar os dados.

Abre o menu **Mesa de agentes** para aceder a **Modelos de circuito** e **Versões anteriores**. Os modelos são cópias independentes no projeto. Cada circuito mantém até 12 desenhos anteriores. Ao abrir uma versão, recebes um rascunho. Guardar um desenho alterado pausa o seu agendamento. Estes registos incluem textos e definições dos blocos. Podes apagar modelos e limpar versões separadamente. Ao partilhar em JSON, só vai o desenho selecionado.

![A aprovação pausa o circuito para reveres a entrada antes de continuar](docs/images/mesa-approval.png)

Experimenta o [exemplo de aprovação offline](docs/examples/approval.json). Descarrega o JSON original e abre **Mesa de agentes → Importar JSON**. Executa o rascunho e aprova a data para veres **ENTREGA NA SEXTA-FEIRA**.

## Guardar e gerir circuitos

- **Guardar** grava o circuito no projeto selecionado. O ponto laranja indica alterações por guardar. Guarda antes de fechar ou trocar de circuito.
- **Reabrir** — no canto superior esquerdo, clica em **Mesa de agentes** e escolhe o circuito pelo nome. A lista indica o número de blocos e o intervalo de cada agendamento. Se faltar um circuito, confirma o projeto.
- **Duplicar** abre uma cópia do desenho sem horário, autorizações ou resultados. Dá-lhe outro nome e guarda-a para conservar as duas versões.
- **Apagar** remove o circuito aberto e o respetivo agendamento após confirmação.

![Lista de circuitos do projeto Pessoal com Triagem de pedidos selecionado e os botões Importar JSON e Exportar JSON](docs/images/mesa-json.png)

*O menu Mesa de agentes reúne os circuitos do projeto e as opções para os duplicar, importar e exportar.*

### Onde fica o JSON?

Ao escolheres **Guardar**, o Orchard grava o desenho em JSON na base de dados local `Orchard.sqlite`. Cada circuito tem uma linha na tabela `orchard_circuits`, associada ao projeto por `pid`. O campo `spec` contém a versão do formato (`version` igual a `1`) e o desenho (`graph`).

- `graph.nodes` guarda os identificadores, os tipos, os nomes, as posições e a configuração dos blocos. Inclui texto colado, instruções, referências a modelos, caminhos relativos e endereços que tenhas indicado.
- `graph.edges` guarda as ligações entre blocos. Cada uma tem uma origem (`from`), um destino (`to`) e uma saída (`port` com o valor `out`, `yes` ou `no`).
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
2. **O ficheiro fica em texto simples, mesmo com o cofre ativo.** Inclui o nome e o desenho com as configurações dos blocos. Revê o texto, os caminhos relativos, os endereços, as instruções e os modelos indicados antes de o enviares. O ficheiro não inclui os documentos originais, os pesos dos modelos, as autorizações, o agendamento nem os resultados.
3. No projeto de destino, abre **Mesa de agentes → Importar JSON** e escolhe o ficheiro. Revê os blocos indicados e escolhe **Abrir cópia**. O circuito fica por guardar. O Orchard não o executa nem o agenda. A importação verifica os metadados locais e assinala os ficheiros e modelos em falta, sem ler o conteúdo. Podes corrigir os blocos assinalados no rascunho.
4. Adapta as referências aos ficheiros e modelos locais. Escolhe **Guardar** para manter a cópia e **Testar até aqui** para verificar um ramo de cada vez. Se quiseres agendá-la, autoriza o horário no relógio.

A Mesa usa o formato próprio `orchard-mesa`. Mantém a versão 1 para os desenhos clássicos. Usa a versão 2 para os blocos Aprovação e Supervisor, que requerem o Orchard 3.7 ou posterior. O limite é de 2 MiB por ficheiro. Os fluxos JSON do n8n são incompatíveis com este formato. Abre o [exemplo do n8n](n8n-exemplo.json) no editor do próprio n8n.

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

- Clica num bloco da coluna esquerda ou arrasta-o para a grelha. Arrasta o corpo de um bloco para o deslocar.
- Clica numa saída e depois numa entrada, ou arrasta o cabo entre as duas. Clica na seta do cabo para o desligar. Uma saída pode alimentar vários blocos. Para receber duas ou mais entradas, usa **Juntar**.
- Arrasta o fundo para navegar. Usa a roda, a pinça ou os botões de zoom. A tecla **0** enquadra a Mesa. **Organizar blocos** alinha as colunas de acordo com as ligações.
- Usa Tab para chegar a uma porta ou bloco. As setas movem o bloco focado. Enter abre a edição. Fora de um campo, Delete remove a seleção. Os botões de desfazer e refazer também funcionam com o teclado.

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
| Condição | Procura um termo ignorando maiúsculas e minúsculas. Encaminha o texto por Sim ou Não. |
| Juntar | Combina as entradas ativas pela ordem das ligações. |
| Aprovação | Espera uma decisão humana e só permite execução manual. |
| Supervisor | Verifica critérios com o modelo local. Uma recusa interrompe a execução. |
| Resultado | Mostra a saída na Mesa. É possível ter vários resultados. |

## Agendar e autorizar

A leitura de ficheiros e a consulta de sites exigem autorização em cada execução manual. Confirma os caminhos e os endereços. Cada site recebe o endereço pedido e o teu IP.

1. Guarda o circuito e clica no relógio. Escolhe um intervalo de 1, 6 ou 24 horas.
2. Clica em **Rever horário**. Confirma o projeto, as origens e a frequência antes de escolher **Autorizar**. A primeira execução tem lugar após o intervalo escolhido.
3. Volta ao relógio para consultar o próximo horário e o último resultado agendado, até 12 000 caracteres. Para suspender, escolhe **Sem agendamento → Rever horário**.

O Orchard tem de estar aberto, o computador acordado e o cofre desbloqueado. Para fechar a janela e manter as tarefas ativas, consulta **Automatizações → Segundo plano e notificações**. A Mesa não acorda o computador. O exemplo **Vigiar uma página** resume o conteúdo atual. Para comparar alterações ao longo do tempo, usa [Automatizações](Começar.md#automatizações-e-agendamentos).

A autorização agendada fica ligada ao circuito e à pasta revistos. Guardar alterações pausa o agendamento e limpa o resultado antigo. Mudar a pasta do projeto ou acumular três falhas consecutivas também pausa o agendamento. Revê os acessos no relógio para o retomar.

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
- **Retomar sessão** é opcional. Quando ativado, também recupera os rascunhos locais da Área de trabalho por projeto. Guarda ou descarta alterações pendentes antes de mudar de idioma. Guarda as propostas de IA e os circuitos duplicados antes de sair da Mesa.
- Numa pesquisa direta ou pedido de terminal, os anexos ficam na caixa de mensagem. Se o resumo não tiver citações válidas, o Orchard tenta de novo com os mesmos excertos locais. Se continuar sem conseguir validar a síntese, mostra um excerto identificado.
- A Mesa verifica modelos e ficheiros necessários antes da execução. Na extração de campos simples, pode comparar valores literais com a entrada. Revê os resultados de tarefas abertas antes de os usar.

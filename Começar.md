# Orchard AI 4.1.0 para Mac

Se já usas o Orchard AI 4.0.1, podes [atualizar o Mac diretamente para a 4.1.0](README.pt.md#atualizar-o-mac-para-a-versão-410). Para outras plataformas, consulta o [guia de Windows e Linux](desktop/README.pt.md).

O Orchard usa português quando o sistema está em português e inglês nos restantes casos. Para escolheres o idioma, abre **Definições → Geral → Idioma / Language** ou **Settings → General → Language / Idioma**. Escolhe **Português (Portugal)**, **English** ou **Idioma do sistema** e guarda. Termina a tarefa em curso e guarda os rascunhos antes de mudar de idioma. A janela volta a abrir com os mesmos projetos e conversas.

## Mesa de agentes

Em **Equipa**, escolhe uma das seis sugestões ou cria um agente com as tuas instruções. Para ligar vários agentes, usa **Criar circuito** e escolhe-os por ordem. Cada agente recebe o resultado do anterior. Podes dar a cada um acesso à biblioteca do projeto, visão e memória individual. Revê os projetos e limites antes de guardar. [Guia ilustrado da equipa](README.pt.md#criar-uma-equipa-na-mesa).

Ao partilhares um desenho com agentes da equipa, o JSON v5 mantém os blocos e as tarefas adicionais. Depois da importação ou de um restauro portátil, volta a escolher os perfis neste computador. Num subcircuito usa **Ligações à equipa**.

Em **Simples**, escolhe uma entrada e o passo seguinte para os ligar automaticamente. Em **Avançado**, usa **⌘ K** para procurar blocos e **+** num cabo para intercalar um passo. Podes ativar a gravação automática para manter um rascunho local por projeto.

Escolhe um projeto e abre **Mesa de agentes → Exemplos → Triagem de pedidos**. Clica em **Executar** para experimentar uma condição mesmo sem modelo ou Internet. Em **Revisão por dois agentes**, podes escolher um modelo para cada agente e testar cada ramo separadamente.

Dá um nome ao circuito e escolhe **Guardar**. O desenho fica em JSON na base local do Orchard. Clica em **Mesa de agentes** no canto superior esquerdo para reabrir, duplicar, apagar, [exportar ou importar um circuito](Guia-Mesa.md#partilhar-um-circuito-em-json). As exportações ficam em texto simples, mesmo com o cofre ativo. Revê os dados antes de as partilhar.

Para agendar uma execução, guarda o circuito e usa o relógio. Revê as origens, os registos e as entregas antes de autorizar. A **Aprovação** e os sinais manuais exigem execução manual. O [guia da Mesa](Guia-Mesa.md) explica os blocos, as permissões e os resultados.

### Criar um relatório e detetar alterações

- Abre **Exemplos → Relatório de entregas**. **Extrair** lê as paragens no JSON e **Repetir** numera-as. Abre **Cabos** para ver os tipos de dados. Escolhe **Testar → Simular com amostras** para verificar a lista sem criar ficheiros. Para gerar o PDF, escolhe **Executar**, revê os acessos e, no fim, abre **Caixa → Guia de entrega.pdf → Guardar como…**.
- Em **Exemplos → Detetar alterações**, executa uma vez, muda o estado e volta a executar. **Comparar** deteta a mudança e a **Notificação** aparece na caixa. Em **Dados**, podes consultar ou apagar o valor guardado.

Consulta os [exemplos ilustrados](README.pt.md#relatórios-e-avisos-na-mesa) e o [guia de subcircuitos](Guia-Mesa.md#reutilizar-um-circuito-guardado). A exportação em JSON v4 inclui cópias dos subcircuitos usados. Revê também essas cópias. O restauro de uma cópia de segurança recupera os desenhos e deixa de fora os registos de **Dados** e as entregas da **Caixa**. Guarda documentos importantes à parte.

## Preparar o modelo mais cedo

Em **Definições → Modelos**, ativa **Preparar o modelo ao abrir** e guarda. É opcional e vem desligado. O Orchard tenta carregar em memória o modelo local escolhido agora, ao abrir a aplicação e depois de desbloquear o cofre. Em modo automático prepara o último modelo manual. Cada pedido mantém a escolha automática habitual. A preparação não transfere modelos, não cria conversas nem envia mensagens.

Se a memória disponível for insuficiente, o carregamento fica para o pedido. Podes definir um intervalo de 1, 5, 10 ou 15 minutos de inatividade ou escolher **Libertar memória**. No Ollama, o tempo de retenção é um pedido ao serviço local. O estado e o consumo efetivo dependem também de outras aplicações que o utilizem.

## Conversas e modos

Usa as setas no menu **Conversa**, **Agente** e **Programador**. Enter seleciona e Esc fecha. As sugestões de modo são opcionais. A pasta só é usada depois de escolheres o modo. Ao retomar uma conversa, confirma a mudança de modo se quiseres repetir o pedido com as ferramentas originais. Cancelar mantém a resposta anterior.

O Programador mostra as diferenças e as verificações antes da análise detalhada. Em conversas longas o Orchard reutiliza as mensagens já apresentadas. Na barra lateral, **Automatizações** reúne as tarefas agendadas. Os circuitos têm um relógio próprio na **Mesa de agentes**. Os fluxos de ficheiros e pesquisas ficam em **Ferramentas → Regras do projeto**.

Abre **Orchard AI** no Spotlight ou em `~/Applications/Orchard AI.app`. O primeiro pedido carrega o modelo escolhido se ainda estiver fora da memória. Podes começar por escrever «Ajuda-me a preparar um jantar para seis pessoas. Faz primeiro duas perguntas sobre as preferências do grupo.»

## Ferramentas

Abre **Ferramentas** na barra lateral ou em **+** junto à mensagem. As opções relativas a documentos e tarefas usam o projeto selecionado.

- **[Área de trabalho](Guia-Ferramentas.md)**. Em modo **Conversa**, pede uma lista de compras e escolhe **Abrir na área de trabalho** sob a resposta. Edita o texto, compara com o original, escolhe **PDF** e usa **Guardar como…**. Confere o destino na pasta do projeto. Se o projeto não tiver pasta associada, escolhe o destino na janela do sistema. Para localizar um ficheiro enviado anteriormente, usa **Ferramentas → Pesquisar nos anexos**.
- **[Conversas e equipa](Guia-Conversas.md)**. Experimenta uma versão diferente de um pedido com o lápis junto à tua mensagem. A conversa original mantém-se. Para uma pergunta de texto fora do histórico, abre **Conversa temporária**. A **Equipa local** trabalha em quatro etapas consecutivas e permite rever cada contribuição.
- **[Regras do projeto](Guia-Ferramentas.md)**. Escolhe **Nova regra** para analisar documentos numa pasta, encontrar duplicados ou comparar resultados de uma pesquisa. Confere a frequência e as permissões. Uma regra de pesquisa autorizada pode repetir o pedido à Internet sem nova pergunta a cada execução. Para um lembrete simples, usa [Automatizações](#automatizações-e-agendamentos).
- **[Atividade e permissões](Guia-Ferramentas.md)**. Consulta as ações registadas no projeto. **Desfazer** aparece apenas nas operações compatíveis. O terminal e o envio para o Lixo ficam de fora.
- **[Voz e atalhos](Guia-Acessos.md)**. Ativa **Atalho global** para preparar uma pergunta com **⌥ Espaço** durante a sessão. Também podes capturar uma região, transcrever uma gravação ou autorizar a criação de uma nota ou de um evento no Mac.
- **[Guardian](Guia-Conversas.md#guardian)**. Se o ativares, acompanha alterações visíveis nos programas, nas ligações TCP e no arranque. A observação é parcial e termina ao sair ou bloquear o cofre.
- **[Orchard Remote](Guia-Ferramentas.md)**. Escolhe as permissões para um telemóvel numa rede privada. A sessão HTTPS fica limitada ao projeto e termina ao bloquear o cofre, sair ou atingir oito horas.
- **[Manutenção](Guia-Manutencao.md)**. Em **Cópias → Criar cópia**, guarda a base local num ficheiro encriptado. As cópias exigem as [dependências do cofre](#cofre-local) mesmo quando este está desligado. Mantém em separado os documentos originais, o código e os modelos. O painel também permite migrar para outro computador, consultar o espaço ocupado, fazer um diagnóstico e procurar atualizações no GitHub privado.

## Biblioteca e fontes

**Experimenta com uma garantia.** Escolhe o projeto, abre **Biblioteca → Adicionar documentos** e seleciona o PDF do contrato. Abre uma conversa nesse projeto e pergunta «Quando termina a garantia da chaleira? Indica a data e cita a fonte.» Clica em **D1** na resposta para conferir a passagem e a página. O número corresponde à posição da página no PDF, que pode diferir da numeração impressa.

- **Pesquisar.** Escreve um termo na Biblioteca ou usa **⌘K → Documentos do projeto**. A pesquisa considera nomes e texto, ignora maiúsculas e acentos e apresenta até 30 resultados. Abre um resultado para percorrer os excertos. Os documentos sem paginação têm excertos numerados.
- **Perguntar.** Abre um documento e escolhe **Perguntar** para limitar a próxima consulta da biblioteca a esse ficheiro. Podes pedir «O que diz a página 8?». O histórico e os anexos da conversa continuam disponíveis. Para um pedido independente, começa uma conversa nova.
- **Comparar.** Com duas faturas ativas, experimenta «Compara o consumo de eletricidade nas faturas de junho e julho. Cita cada valor.» Em **Conversa** sem ferramentas o Orchard procura automaticamente passagens nos documentos ativos do projeto. Desliga **Biblioteca** junto da mensagem para saltar a consulta nessa pergunta. Os modos Agente e Programador, as pesquisas na Internet e os comandos ficam fora desta consulta.
- **Conferir.** A lista **Excertos consultados** contém as passagens enviadas ao modelo, mesmo que a resposta não cite todas. Cada resposta começa de novo em D1. Se o modelo omitir uma citação ou indicar um número inexistente, surge um aviso. Uma referência permite conferir o texto. O modelo pode interpretar mal uma passagem e o reconhecimento de texto pode falhar.
- **Gerir.** Desativa um documento para o excluir das próximas respostas e continuar a pesquisá-lo manualmente. Para o remover, abre-o, usa o caixote e confirma. O original fica intacto. Os excertos já consultados ficam guardados nas respetivas conversas e acompanham a exportação em Markdown ou PDF. Se quiseres eliminar essas cópias, apaga também as conversas e exportações correspondentes.

### O que fica no Mac

A biblioteca guarda o texto e um índice comprimido na base local de cada instalação. O cofre opcional abrange ambos. A importação é uma cópia do texto naquele momento. Se o original mudar, retira o documento e adiciona-o novamente. Os anexos de uma conversa continuam separados. A biblioteca funciona sem Internet nem modelos adicionais. Para vigiar uma pasta em separado, cria uma regra em [Regras do projeto](Guia-Ferramentas.md).

A pesquisa dá peso a termos distintivos e palavras próximas. Usa palavras do documento para obter melhores resultados. O modelo recebe até quatro excertos completos por pergunta, conforme o espaço disponível. Para documentos longos, pede uma página ou secção de cada vez. Um resumo pode deixar de fora pormenores.

Cada projeto admite até 128 documentos e oito milhões de caracteres. Aplicam-se os [formatos e limites por ficheiro](#trabalhar-com-documentos), incluindo 20 MiB e 600 000 caracteres. Um PDF deve permitir cópia e ter até 600 páginas, com até 32 páginas a precisar de reconhecimento de texto. Nas imagens, a biblioteca guarda só o texto reconhecido. Para analisar os píxeis, anexa a imagem à conversa.

## Automatizações e agendamentos

Abre **Automatizações** na barra lateral. Se já tiveres automatizações, escolhe **Nova automatização**. Podes preencher o formulário de uma das quatro tarefas ou usar **Descrever tarefa**. Experimenta «Resumo semanal à sexta-feira às 18:00» e clica em **Preparar proposta**. O Orchard interpreta frases simples em português neste computador, sem usar o modelo nem consultar o destino.

Confere o projeto, o horário, as condições e os acessos. Corrige o formulário se necessário. Só **Rever autorização → Autorizar e ativar** inicia a tarefa. Cada autorização vale para um agente. A proposta expira em três minutos e só pode ser usada uma vez.

| Tarefa | Exemplo | Resultado |
| --- | --- | --- |
| Vigiar um site | Avisar quando aparecer «Inscrições abertas» | A expressão é procurada no Mac. Recebes um aviso se já existir na primeira leitura, se aparecer mais tarde ou se desaparecer. |
| Vigiar um ficheiro | Acompanhar `Notas/agenda.md` na pasta do projeto | Compara o conteúdo de um ficheiro de texto ou código com a última leitura concluída. |
| Criar lembrete | Rever as despesas às sextas-feiras às 18h | Mostra um aviso local com a mensagem escolhida. |
| Resumir atividade | Receber um balanço diário às 19h | Conta verificações, avisos, falhas e lembretes das outras automatizações do projeto desde a ativação ou o último resumo. |

**Experimentar sem rede.** Cria um lembrete para amanhã. Confirma o horário, abre a atividade da automatização e escolhe **Executar agora**. Uma execução manual substitui o disparo de uma tarefa pontual. Verifica o aviso e escolhe **Revogar e apagar** para remover o teste.

### Segundo plano e notificações

Em **Automatizações → Segundo plano e notificações** tens duas opções independentes. Ambas vêm desligadas e aplicam-se a todos os projetos.

- **Continuar ao fechar a janela** mantém as automatizações autorizadas em execução. Usa a folha na barra de menus ou o ícone da Dock para voltar. Com a opção desligada, fechar a janela suspende novas execuções até voltares a abri-la. Podes minimizar a janela sem interromper os agentes.
- **Notificações do sistema** pede permissão ao macOS para mostrar um aviso genérico quando a janela está em segundo plano. A entrega depende das definições do sistema. Consulta **Automatizações → Por ler** mesmo que não recebas uma notificação. A Dock e a barra lateral também indicam avisos.

O Mac tem de estar acordado e o cofre desbloqueado. Sair com **⌘Q** interrompe os agentes. O Orchard não inicia automaticamente com o Mac. Ao retomar, uma tarefa vencida corre uma vez, mesmo que já tenham passado vários intervalos. Evita usar lembretes como alarme crítico.

### Horários e atividade

- Podes escolher uma data e hora, um horário diário ou semanal, ou um intervalo de 15 a 10 080 minutos. Os intervalos começam logo após a autorização. Os horários usam a hora local. Os resumos são diários ou semanais.
- Podes ter até 32 automatizações. O Orchard mantém as últimas 20 entradas por automatização e faz uma verificação de cada vez. Os lembretes podem surgir durante uma consulta. Em caso de erro, aumenta a espera entre verificações por intervalo. Após três falhas seguidas numa tarefa recorrente, o agente fica em pausa.
- Escolhe **Pausar** ou **Pausar todos** para impedir novas verificações e interromper as que estão em curso. Um pedido já enviado pode chegar ao site. O Orchard descarta o resultado de uma tarefa cancelada. **Retomar** pede confirmação.
- **Editar** pede uma nova autorização e reinicia a referência e o histórico. **Revogar e apagar** remove a tarefa e os registos. Apagar o projeto apaga também os seus agentes. Mudar ou retirar a pasta suspende as respetivas verificações de ficheiros.

### O que pode ser consultado

Uma autorização para sites permite pedidos de leitura ao endereço HTTPS público apresentado, incluindo o caminho e os parâmetros. O site recebe o pedido e o endereço IP da ligação. Não incluas dados pessoais, chaves ou ligações privadas. O Orchard não envia a expressão a procurar, conversas, cookies, memórias ou ficheiros. Verifica o destino antes de ligar e não segue redirecionamentos. Se o site mudar de endereço, revê e autoriza a página final.

A leitura aceita texto ou HTML simples até 1 MiB e tem um prazo de cerca de 20 segundos. Páginas que exigem JavaScript, autenticação ou respostas comprimidas podem falhar. A pesquisa ignora diferenças de maiúsculas e espaços repetidos. Sem expressão, a primeira leitura estabelece uma referência. Uma alteração na data, num anúncio ou no rodapé pode gerar um aviso. Para detetar mudanças num único evento, escolhe uma expressão estável.

**Alertas de preço.** Em **Vigiar um site**, preenche **Preço abaixo de (€)**. O Orchard guarda o preço observado no histórico e avisa se o primeiro valor for inferior ao limite ou se voltar a descer abaixo dele. A página tem de indicar um preço inequívoco em euros (€ ou EUR). Se houver vários, indica uma expressão que apareça até 80 caracteres antes do preço pretendido. Uma leitura sem preço claro conta como falha.

### Comparar texto e voltar a avisar

Nos sites e ficheiros, abre **Comparar texto e voltar a avisar**. As duas opções são facultativas.

- **Guardar excertos para ver alterações** permite guardar localmente até 4096 caracteres de referência e até 320 de cada versão por alteração nas últimas 20 entradas. Os excertos podem incluir dados pessoais ou omitir uma mudança fora da amostra. Sem esta opção, o Orchard guarda apenas a configuração, o estado de comparação e registos breves, incluindo o preço quando aplicável.
- **Voltar a avisar após** permite receber um lembrete adicional 15 a 10 080 minutos depois de um aviso de alteração ou de uma condição atingida. Só está disponível em verificações recorrentes. Cada agente admite um lembrete pendente. Colocá-lo em pausa cancela esse lembrete.

A vigilância de sites e ficheiros em **Automatizações** funciona sem modelo e não executa comandos, grava nos ficheiros do projeto ou envia dados ao n8n. Na **Mesa de agentes**, um circuito agendado pode usar um modelo local nos blocos **Agente**. O modo **Agente** da conversa continua a pedir aprovação para cada operação.

## Cofre local

A encriptação é opcional. A atualização não escolhe uma palavra-passe nem altera a proteção por iniciativa própria.

1. Confirma que o Orchard 4.1.0 abriu corretamente e fecha outras versões. Guarda uma cópia segura antes da migração.
2. Em **Definições → Privacidade → Ativar encriptação**, escolhe uma palavra-passe única de pelo menos 12 caracteres. Guarda-a num local seguro. **Não existe recuperação da palavra-passe.**
3. Usa **⇧⌘L** ou o cadeado para bloquear. Guarda primeiro o trabalho pendente. O bloqueio descarta os anexos por enviar e o texto ainda por guardar. A opção [Retomar sessão](Guia-Conversas.md#retomar-a-sessão-ou-conversar-temporariamente) permite guardar rascunhos de texto e a posição de leitura. Vem desligada. Os agentes só retomam ao desbloquear. Minimizar ou fechar a janela não equivale a bloquear o cofre.
4. Para mudar a palavra-passe ou desativar a encriptação, confirma a palavra-passe atual em **Definições → Privacidade**. Desativa o cofre antes de voltares a uma versão anterior sem suporte para o formato.

O cofre protege o conteúdo da base de dados local, incluindo conversas, biblioteca, referências, texto dos anexos, imagens guardadas, preferências, memórias, circuitos da Mesa, agentes e respetivos registos. Não cobre ficheiros originais, cópias de segurança anteriores, exportações, conteúdo do terminal fora da base ou dados em memória enquanto está aberto. A ativação não garante a eliminação de cópias antigas do disco. Se tiveres feito uma cópia sem encriptação, guarda-a de forma adequada.

O formato usa [Argon2id](https://doc.libsodium.org/password_hashing/default_phf) e [XChaCha20-Poly1305](https://doc.libsodium.org/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction) da libsodium. A instalação precisa de Python com serialização SQLite e de `/opt/homebrew/opt/libsodium/lib/libsodium.dylib`. Mantém esta biblioteca instalada enquanto usares o cofre. O Orchard verifica a integridade antes da troca. O cofre abre a base em memória e volta a encriptá-la quando grava alterações. Por esse motivo, a ativação admite bases até 128 MiB, com crescimento até 160 MiB. Ao aproximar-te do limite, desativa a encriptação antes de guardar mais dados. A utilização normal sem cofre mantém a base SQLite em disco.

## Modos e definições

A barra mantém **Conversa**, **Agente** e **Programador** no seletor de modo. O menu **+** reúne os anexos e as ferramentas disponíveis. Em modo Programador, as operações na pasta original ficam fora deste menu. A indicação de cópia isolada aplica-se à edição do código.

Abre **Definições** com ⌘,. Em **Geral** escolhe o tema e o tamanho do texto. Em **Modelos** consulta o modelo de conversa e a disponibilidade do gerador. Em **Personalização** define preferências e memórias. **Privacidade** explica o armazenamento local. Em **Avançado** ficam as opções de recuperação e a ligação opcional ao n8n.

### Conversas e memórias

- No menu **…** de cada conversa podes fixar, arquivar, mudar o título ou exportar uma transcrição em Markdown ou PDF. A transcrição inclui o texto e referências às imagens. Guarda os PNG em separado através da galeria.
- **⌘K** encontra mensagens e títulos mesmo sem acentos. Podes limitar a pesquisa ao projeto ou ao arquivo. Seleciona o excerto para ir à mensagem correspondente. Usa o ícone de arquivo junto a **Conversas** para voltar a mostrar uma conversa arquivada.
- **Definições → Personalização → Gerir memórias** permite guardar, editar e apagar notas para este projeto ou para todos os projetos. Também podes usar o botão de memória sob uma resposta. Revê o texto e escolhe onde guardar. Cada nota admite 320 caracteres. Cada âmbito admite 24 notas e 1600 caracteres no total.
- Só entram memórias que escolhas guardar. Desativá-las deixa-as no Mac mas pára de as incluir em novos pedidos. Podem continuar a existir referências em mensagens anteriores. Apagar o projeto apaga as respetivas memórias, conversas e imagens. As memórias globais mantêm-se.

## Imagens

### Ler uma imagem ou digitalização

Cola uma captura com **⌘V**, arrasta um ficheiro ou usa **+ → Analisar imagem**. Podes perguntar «Que erro aparece nesta janela?» ou «Compara os dois gráficos». Os modelos originais Qwen3.5 4B e 9B usam os componentes de visão já incluídos nos seus pesos. A app envia ao modelo uma versão reduzida, de até 640 píxeis por lado. Para ler pormenores, recorta a zona relevante. O modelo pode enganar-se. A representação visual de uma imagem animada usa o primeiro fotograma.

O reconhecimento de texto (OCR) usa o Apple Vision no Mac. As variantes Heretic e Abliterated recebem só o texto reconhecido. Em PDFs, a janela usa PDFKit e aplica OCR às páginas sem texto selecionável, até 32 páginas digitalizadas por ficheiro. A primeira utilização pode demorar. Confere acentos, valores e nomes no original. A interpretação do PDF baseia-se no texto extraído. Para analisar o aspeto de uma página envia também uma captura.

### Criar imagens

Em **+ → Criar imagem** ou **Imagens → Criar imagem**, escreve uma descrição. Experimenta «Uma pequena casa branca entre laranjeiras à beira de um lago ao amanhecer». Escolhe um dos sete estilos e o tamanho quadrado (512 × 512), horizontal (640 × 448) ou vertical (448 × 640). A opção de adaptação para inglês usa o Qwen 4B local sem histórico nem memórias. Quando necessário o gerador recebe o texto original.

O modelo de conversa é libertado antes da criação. Podes cancelar com **Esc**. A imagem concluída aparece na conversa e na galeria **Imagens**, que reúne todos os projetos. Abre a imagem para guardar o PNG, apagar ou variar a descrição. **Variar** inicia outra criação a partir do texto. Apagar a imagem remove-a da galeria e da conversa e mantém o pedido. Apagar a conversa remove as imagens associadas. Os ficheiros exportados ficam no destino escolhido.

### Instalar o gerador opcional noutro Mac

Só é preciso se em **Definições → Modelos** o gerador aparecer como ausente. Usa [Draw Things CLI](https://github.com/drawthingsai/draw-things-community/releases/tag/v26.1128.0) para Apple Silicon e DreamShaper v8 de 8 bits. Os três ficheiros de pesos e o executável ocupam cerca de 1,53 GB no total. O pacote do Orchard não os inclui. A transferência inicial usa a Internet. Depois o Orchard executa o gerador em modo local, com acesso remoto e transferências automáticas desativados.

O exemplo seguinte instala o motor numa pasta nova. Requer a ferramenta `gh` e espaço livre para a transferência. Se a pasta já existir, verifica o conteúdo antes de decidir o que fazer.

```sh
(
  set -e
  base="$HOME/Library/Application Support/Orchard AI/Art"
  mkdir -p "$HOME/Library/Application Support/Orchard AI"
  mkdir -m 700 "$base"
  cd "$base"
  gh release download v26.1128.0 --repo drawthingsai/draw-things-community --pattern draw-things-cli
  echo '6e29cdde08ccd07d29b429caf09d5178a5b3d4db30253a680c74ba95f76cc2b3  draw-things-cli' | shasum -a 256 -c -
  chmod 700 draw-things-cli
  mkdir Models
  ./draw-things-cli models ensure --models-dir "$base/Models" --model dreamshaper_v8_q6p_q8p.ckpt
)
```

## Escolher um modelo

No seletor do topo, abre **[Gerir modelos](Guia-Modelos.md)**. Pesquisa os instalados, fixa favoritos e usa a opção **Usar** para trocar de modelo. Podes adicionar modelos MLX de texto em pastas locais compatíveis ou, com o Ollama aberto, explorar outras famílias no catálogo. O Orchard mantém as escolhas e os modelos originais.

Também podes ligar o [LocalMaxxer 0.3.0](Guia-Modelos.md#localmaxxer-opcional-no-mac) para conversar e usar os agentes de texto da Mesa. O motor e os modelos são opcionais e instalam-se em separado. Em **Gerir modelos → LocalMaxxer**, compara os requisitos e revê o acesso antes de ativar a ligação.

Clica no nome do modelo no canto superior direito ou abre **Definições → Modelos → Modelo local**. O Orchard guarda a tua escolha e muda de modelo quando envias a próxima mensagem. Podes manter a mesma conversa. O nome junto de cada resposta indica o modelo que a escreveu.

| Modelo | Edição | Quando escolher |
|---|---|---|
| Qwen3.5 4B | Original | Para respostas rápidas no dia a dia. |
| Qwen3.5 9B | Original | Para tarefas mais exigentes, com maior uso de memória. |
| [Qwen3.5 4B Heretic](https://huggingface.co/McG-221/Qwen3.5-4B-heretic-mlx-4Bit) | McG-221 · 2,39 GB | Para experimentar uma variante pequena com menos restrições. |
| [Qwen3.5 9B Abliterated](https://huggingface.co/lukey03/Qwen3.5-9B-abliterated-MLX-4bit) | lukey03 · 5,06 GB | Para experimentar uma variante maior com menos restrições. |

As variantes da comunidade podem recusar alguns pedidos ou cometer erros. As autorizações de pesquisa, terminal e alterações a ficheiros são controladas pelo Orchard e aplicam-se aos quatro modelos.

Todos usam MLX a 4 bits. O Orchard mantém um modelo de cada vez. Em **Definições → Modelos → Libertar o modelo após**, escolhe 1, 5, 10 ou 15 minutos de inatividade. O valor inicial é 5 minutos. Também podes escolher **Definições → Modelos → Libertar memória**. A JUL pode manter o seu próprio processo em simultâneo.

### Automático e desempenho

No menu do modelo, escolhe **Automático** para deixar o Orchard escolher entre os originais 4B e 9B instalados. Os pedidos curtos favorecem rapidez. O código, a análise, o raciocínio e o uso de ferramentas favorecem o modelo com maior capacidade se houver memória suficiente. Cada pedido mantém o mesmo motor até ao fim. Para consultar o motivo, clica no modelo por baixo da resposta. Selecionar um modelo pelo nome volta ao modo manual, incluindo para variantes da comunidade.

Abre **Desempenho e recursos** no mesmo menu. O painel indica o espaço livre no volume de dados, o espaço dos modelos no disco e uma estimativa de memória disponível. Escolhe até oito modelos instalados e clica em **Testar seleção**. Cada modelo é carregado separadamente com um pedido fixo de até 48 tokens de resposta. A conversa, os documentos e as ferramentas ficam fora do teste.

O primeiro tempo inclui o carregamento. A velocidade indica quantos tokens o modelo gera por segundo. A memória indica o pico medido pelo MLX quando disponível. As outras aplicações abertas podem afetar os valores. Estes testes medem desempenho. A adequação de uma resposta à tarefa continua a depender do modelo e do pedido.

Podes cancelar durante o teste. Os resultados completos ficam na base local e ajudam a estimar a rapidez de respostas curtas. **Limpar resultados** apaga as medições após confirmação e mantém os modelos instalados.

## Raciocínio

Carrega em **Raciocínio** na barra da mensagem antes de enviar uma pergunta. O botão fica verde quando está ativo. A aplicação guarda a escolha para as próximas conversas. Carrega outra vez para voltar às respostas rápidas.

Esta opção ativa o raciocínio local do Qwen3.5 4B e 9B. Experimenta-a em problemas de lógica, cálculo ou planeamento. Pode acrescentar dezenas de segundos a cada resposta. O indicador **A raciocinar** mostra o tempo decorrido e podes interromper com **Esc**. A conversa guarda a resposta e a duração, sem o rascunho interno. Se quiseres perceber o resultado, pede «Explica os passos da solução e como posso verificá-la».

O modelo dispõe de até 1024 tokens adicionais para raciocinar antes de responder em cada chamada. Também podes ativar esta opção na pesquisa e no Agente. Operações diretas como `/terminal pwd` apresentam a confirmação sem passar pelo modelo.

## Conversar, ditar e ouvir

- **Enter** envia. **Shift + Enter** cria uma nova linha. O quadrado ou **Esc** interrompe a resposta.
- **⌘N** começa uma conversa. **⌘K** pesquisa títulos e mensagens em todos os projetos. **⌘B** recolhe a barra lateral. **⌘,** abre as definições. **⌘Q** encerra a aplicação.
- Podes ditar até 25 segundos em português de Portugal ou inglês. O ditado e a leitura em voz alta usam o idioma da interface. No primeiro uso, o macOS pede acesso ao microfone. Carrega outra vez para terminar, revê a transcrição e envia. O áudio do ditado fica em memória.
- O altifalante lê a resposta em voz alta. Os outros botões permitem copiar o texto e repetir a última resposta. Usa as reticências para mudar o título ou apagar a conversa.

## Respostas longas

A resposta continua na mesma mensagem até o modelo indicar que terminou. Para parar antes disso, usa o quadrado ou **Esc**. O texto já apresentado fica guardado. Se o modelo entrar num ciclo prolongado de repetições idênticas, o Orchard interrompe a geração e mostra um aviso.

Durante uma geração longa, o Orchard mantém o pedido e uma janela dos 16 384 tokens mais recentes na memória de atenção. O modelo pode perder pormenores das primeiras partes em respostas muito extensas. O texto completo continua disponível no histórico.

A atualização aplica-se a respostas novas. As respostas antigas ficam como foram guardadas. O assunto do pedido e o histórico não alteram a extensão da resposta. Continuam a aplicar-se a capacidade de contexto do modelo e a deteção de ciclos de repetição. As respostas e eventuais recusas também dependem do modelo instalado.

## Trabalhar com documentos

Arrasta um ficheiro do Finder para a janela ou usa **+ → Anexar ficheiros** ou **⌘O**. Por exemplo, anexa um PDF com texto selecionável e pede «Que datas e tarefas aparecem neste documento? Indica a passagem que justifica cada uma.»

A aplicação lê texto e código, CSV/TSV, PDF, o corpo de DOCX, células de XLSX, texto dos diapositivos de PPTX, RTF, OpenDocument (ODT, ODS, ODP), EPUB, assunto e corpo de EML, células de notebooks IPYNB, legendas e calendários. Lê como texto formatos como JSON, YAML, HTML, GeoJSON e GPX. Ignora os anexos de emails e as saídas de notebooks. Não executa macros nem recalcula fórmulas. A leitura de novos formatos não aumenta as permissões de escrita do Agente. Aceita até seis ficheiros por mensagem e até 20 MiB e 600 000 caracteres extraídos por ficheiro. Evita documentos com credenciais. A aplicação bloqueia alguns padrões sensíveis, mas esse filtro pode falhar.

O modelo recebe as mensagens recentes da conversa, instruções pessoais e de projeto e texto dos seis anexos mais recentes. Em documentos grandes escolhe excertos relevantes para a pergunta. Podes pedir por uma secção ou termo específico. O contexto inicial usa até 8192 tokens de entrada. Revê os resultados importantes no original.

## Criar um projeto e usar o Agente

1. Clica em **+** junto de **Projetos**. Escolhe o nome e, se quiseres, uma pasta e instruções para esse projeto. Cada conversa tem o seu histórico. As instruções do projeto aplicam-se a todas as conversas que lhe pertencem.
2. Escolhe **Conversa → Agente** na caixa de mensagem. Se ainda não houver uma pasta, podes associá-la aí. Escolhe uma pasta de trabalho específica. O Agente pode consultar automaticamente ficheiros suportados nessa pasta e subpastas.
3. Experimenta «Lê notas.txt e prepara um resumo em resumo.md». Confere o caminho e o conteúdo da proposta. Só **Criar ficheiro** ou **Aplicar alteração** grava a mudança. **Recusar** mantém o original. A edição com pré-visualização funciona para texto e código, um ficheiro de cada vez.
4. Cada escrita deve caber em 256 KiB e usar uma pasta existente. Os originais substituídos ficam em `~/Library/Application Support/Orchard AI/Backups`. Para recuperar uma versão, abre essa pasta no Finder com **⌘⇧G**, identifica o original pelo nome e data e copia-o para o projeto. As cópias são independentes da conversa.

## Programador offline

O Programador já segue desenvolvimento orientado por especificações (SDD). Podes escrever só o pedido. Se faltar uma decisão essencial, o modelo deve perguntar antes de avançar. Para pedir uma explicação, podes escrever «Explica como funciona o Programador, sem editar». Confirma que a janela mostra **Autorizar leitura**. Essa autorização permite apenas procurar e ler código.

Para melhorar a própria app, escolhe **+ → Desenvolver o Orchard AI**. O atalho seleciona ou cria um projeto ligado ao código em `~/Documents/ChatGPT/PC/Orchard-AI`. Se já estiveres nessa pasta ou a tiveres mudado de sítio, usa **Conversa → Programador** no projeto correspondente. Para outro projeto, escolhe a pasta desse código. Usa a pasta que contém os ficheiros de código, como `service.py` e `Mac.swift`.

Escolhe **Qwen3.5 9B** para começar. O modelo interpreta o pedido e escreve as alterações. O Orchard procura trechos no projeto, testa o resultado e controla as autorizações. Para acrescentar uma ferramenta nova, descreve o que deve fazer, os dados a que pode aceder e como testar o resultado. O modelo pode enganar-se. Faz pedidos pequenos e revê as diferenças, incluindo alterações aos testes e às permissões.

> Em ui/index.html, acrescenta uma dica ao botão Raciocínio a dizer que o processamento é local. Mantém o texto visível do botão e verifica a compilação.

1. Em **Autorizar esta tarefa**, revê a pasta e as verificações. Os testes e a compilação podem executar código do projeto numa cópia temporária com rede bloqueada. Usa apenas projetos de confiança.
2. O Programador cria um índice e lê o código relevante. Antes da primeira edição, regista o objetivo, os critérios de aceitação e como verificar o resultado. O modelo deve rever as diferenças e chamar `finish_changes` com um resumo e a revisão. Se a validação falhar, pode tentar corrigir o código e voltar a validar até duas vezes. **Esc** ou o botão de paragem interrompe o trabalho em curso.
3. Compara a **Análise do modelo** com as **Verificações automáticas**. Abre as diferenças de cada ficheiro. Os testes existentes que foram modificados aparecem destacados para poderes confirmar que mantêm as verificações originais. **Aplicar ao projeto** grava o conjunto e cria cópias de segurança. Uma mudança no projeto durante a revisão invalida a proposta. **Recusar** descarta a cópia e mantém os originais. Podes voltar a consultar os critérios, a revisão e os resultados no **Relatório do Programador** da conversa.
4. No próprio Orchard, a compilação exige testes, assinatura local, verificação do arranque do serviço e comparação dos recursos. A segunda decisão **Instalar aplicação** substitui `~/Applications/Orchard AI.app`. A versão instalada corre com o acesso normal da app. Se preferires **Manter a versão atual**, o código já gravado fica no projeto.
5. Depois de instalar, sai com **⌘Q** e volta a abrir pelo Spotlight nos três minutos seguintes. Se a nova janela não confirmar o arranque nesse prazo, o supervisor repõe a app anterior. A confirmação de arranque não verifica todas as funcionalidades. Evita reiniciar o Mac durante a troca porque isso interrompe o supervisor.

Com a caixa de mensagem vazia, **Testar e compilar** ou o comando `/compilar` (também `/build`) verifica o código do Orchard tal como está e oferece a instalação. Para apenas verificar, envia `/testar` ou `/test`. Noutros projetos, **Correr testes** procura testes Python com unittest e testes Node.js com node --test. Os dois atalhos funcionam sem pedir ao modelo que edite. Se falharem, podes pedir na mensagem seguinte «Corrige a causa do último erro sem alterar o teste». A app não descarrega dependências. Guarda no Mac o Python MLX, os modelos e as ferramentas de compilação.

### Como recuperar

- Em **Definições → Avançado → Recuperação do Programador → Repor código**, confirma a pasta e os ficheiros. Cada reposição desfaz a última gravação do Programador, incluindo a remoção dos ficheiros criados nessa tarefa. O Orchard recusa a reposição se detetar edições posteriores incompatíveis. Mantém até dez registos em `~/Library/Application Support/Orchard AI/CodeHistory`, além das cópias individuais em `Backups`.
- **Repor aplicação** recupera a versão instalada anterior e mantém o código do projeto. Sai com **⌘Q** e reabre. A reposição do código e a da aplicação são independentes.
- Se a app não abrir, fecha-a e usa **⌘⇧G** no Finder para ir a `~/Library/Application Support/Orchard AI`. Abre **Repor Orchard.command**, confirma a versão e escreve `REPOR` no Terminal. Este recurso fica disponível depois da primeira instalação com cópia de recuperação.

### Âmbito dos testes

O Programador trabalha com texto UTF-8 em pastas existentes e pode consultar recursos gráficos para a compilação. Exclui caminhos ocultos, ligações, ficheiros com indícios de credenciais, pastas de dependências como `node_modules` e `vendor` e pastas de resultados e compilação. Projetos muito grandes podem exigir uma subpasta. O índice admite 5000 ficheiros e 64 MiB. Entram textos até 2 MiB e recursos até 8 MiB. O modelo recebe o índice por relevância e excertos dentro do seu limite de contexto.

Uma tarefa admite até 12 ficheiros, 24 edições e 48 chamadas a ferramentas. Cada ficheiro editado admite 256 KiB e o conjunto editado até 512 KiB. Os validadores cobrem a sintaxe de Python, JSON, plist, JS, TS, Swift e shell conforme as ferramentas instaladas. Para outros formatos, o relatório indica quando houve apenas leitura UTF-8. O Orchard executa uma seleção dos seus testes compatível com o isolamento. A validação não substitui experimentar a nova funcionalidade na janela.

O relatório da tarefa e a saída limitada dos testes ficam guardados no histórico local. Não há pesquisa web nem comandos de terminal livres no modo Programador. Os modelos, ferramentas e testes locais não exigem subscrição do ChatGPT.

## Internet

Escolhe **+ → Pesquisar na Internet**, escreve uma pergunta ou termos de pesquisa e envia. Também podes usar `/web Torre de Belém`. Na janela **Autorizar pesquisa na Internet?** confere os termos e os motores que os podem receber. Só **Pesquisar uma vez** inicia a consulta. O botão **Recusar** cancela. Para escolher outros termos, recusa e envia uma nova pergunta.

A aplicação consulta o Bing e, se faltarem resultados relevantes, pode consultar também o Naver. Envia os termos mostrados na confirmação, sem juntar o histórico nem os anexos. Se o modelo propuser uma pesquisa, verifica se os termos incluem informação que preferes manter privada. Como em qualquer consulta HTTPS, o motor recebe informação de ligação, incluindo o endereço IP.

A aplicação recolhe títulos, ligações e excertos de até seis resultados. O modelo prepara uma síntese local. Clica na seta ao lado de uma fonte para ler o excerto ou no título para abrir a página no navegador habitual. Os resultados podem estar incompletos ou desatualizados e a síntese pode conter erros. A aplicação não abre automaticamente os sites dos resultados.

## Terminal

1. Associa uma pasta de trabalho ao projeto. Para introduzir um comando literal, seleciona **+ → Terminal** e escreve, por exemplo, `ls -lh`. Em alternativa escreve `/terminal pwd` no modo Conversa.
2. Para pedir ao Qwen que proponha o comando e explique o resultado, escolhe **Conversa → Agente** e escreve «Executa no terminal o comando pwd e explica o resultado».
3. Revê a linha completa e a pasta. **Executar uma vez** aprova toda a linha, incluindo comandos encadeados. Cada nova linha requer uma autorização própria. **Recusar** não executa nada.
4. A saída, os erros e o código de saída ficam na conversa. Podes interromper pelo quadrado ou por **Esc**. Interromper não desfaz efeitos que já ocorreram.

Cada execução abre uma sessão zsh de uma linha, sem interação, com limite de 90 segundos e até 32 KiB de saída visível. O perfil do macOS restringe as escritas à pasta autorizada e aos temporários, com rede e privilégios de administrador bloqueados. Não há sessão persistente. Comandos aprovados podem alterar ou eliminar ficheiros do projeto de forma definitiva, sem pedir uma segunda confirmação e sem criar cópias de segurança. Verifica scripts e comandos antes de aprovares. Não introduzas chaves de acesso, palavras-passe nem outros segredos.

## Organizar ficheiros e usar o Lixo

Em **+ → Organizar ficheiros**, escolhe uma operação e indica o caminho a partir da pasta do projeto. Podes usar o modo Agente para pedir a operação por palavras tuas. Os atalhos abaixo permitem introduzir os caminhos diretamente.

| Pedido | Efeito depois de confirmares |
| --- | --- |
| `/pasta Relatórios` | Cria uma pasta. |
| `/copiar notas.txt -> Relatórios/cópia.txt` | Mantém o original e cria uma cópia. |
| `/mover notas.txt -> resumo.txt` | Muda o nome. Se indicares outra subpasta, move o ficheiro. |
| `/lixo exemplo.zip` | Move um único ficheiro para o Lixo do Mac. |

Não uses aspas nos atalhos mesmo que o caminho tenha espaços. O destino deve estar livre e a pasta de destino já deve existir. As operações de cópia, movimento e Lixo só aceitam um ficheiro por pedido. Para recuperar um ficheiro, abre o Lixo no Finder e usa **Repor** enquanto ele lá estiver.

As opções Internet e Terminal aplicam-se à mensagem seguinte. Para desativar uma opção antes de enviar, clica nela de novo. O botão **Pesquisar** na barra lateral continua a procurar no histórico local.

## Privacidade e dados locais

Nas conversas normais, o histórico, as pesquisas, os excertos, os comandos e saídas, as preferências, as memórias, as imagens geradas, as versões reduzidas das imagens anexadas e o texto extraído dos anexos ficam em `~/Library/Application Support/Orchard AI/Orchard.sqlite` na tua conta. A base não tem encriptação adicional da aplicação até ativares o [cofre local](#cofre-local). Apagar uma conversa também remove o texto dos anexos do respetivo histórico. Os ficheiros originais ficam na pasta onde estavam.

A interface comunica com o serviço Python por canais locais. A conversa local não requer chave de API, servidor web ou Internet. A pesquisa pública, a verificação de sites e a consulta de atualizações precisam de ligação. Só ao ativares o Orchard Remote é que a app abre uma porta HTTPS na interface de rede escolhida para o telemóvel. A aplicação reutiliza o Python MLX e as pastas `qwen4` e `qwen9` em `~/Library/Application Support/Orchard Works/Pilotagem/v4`. Mantém essa instalação. As duas variantes ficam separadas em `~/Library/Application Support/Orchard AI/Models`. Cada pasta inclui um ficheiro `origin.json` com a origem, a revisão e a soma de verificação dos pesos. A leitura de PDF pelo Agente e o método alternativo de extração usam o pdftotext local. A app está compilada para Apple Silicon com macOS 26 ou mais recente.

## n8n opcional

A Mesa funciona sem n8n e usa um formato JSON próprio. A integração com o n8n começa desligada. O [exemplo de contagem de palavras](n8n-exemplo.json) pode ser importado no editor local do n8n. Para ensaiar sem publicar, põe o nó **Receber texto** à escuta de um evento de teste e guarda `/webhook-test/orchard` em **Definições → Avançado → Automatização local com n8n**. Na resposta a experimentar, clica no ícone do fluxo, revê o texto e confirma. O resultado aparece no nó **Contar palavras** do editor.

Para outros fluxos locais usa o caminho de um webhook POST em `127.0.0.1:5678`. A app envia só o texto da resposta selecionada no campo JSON `text`. Um fluxo pode contactar serviços externos, por isso confirma as ações configuradas no n8n. Apaga o caminho e guarda para desligar a integração.

## Código e testes

Os cenários `bash tests/window.sh routines` e `bash tests/window.sh vault` cobrem a revisão de uma página sem a contactar, o agendamento de um lembrete, a verificação de um ficheiro local e a mudança da proteção de uma base descartável. Exigem uma compilação com `ORCHARD_DEBUG=1 ./build.sh`. A bateria Python simula o relógio, o DNS e o transporte das páginas, incluindo falhas e cancelamentos.

`./build.sh` compila e assina localmente `build/Orchard AI.app`. A instalação na pasta Aplicações é uma cópia independente. O modo de testes é criado com `ORCHARD_DEBUG=1 ./build.sh`. Corre `bash tests/window.sh flow` e `bash tests/window.sh reject` nessa compilação para validar a interface com dados temporários.

Para validar as confirmações do Programador na janela usa `bash tests/window.sh programmer`. Para testar a edição de vários ficheiros com um modelo real define `ORCHARD_PROGRAMMER_MODEL=9` nos testes Python.

O cenário adicional `bash tests/window.sh internet` faz uma pesquisa de teste sobre a Torre de Belém, executa comandos numa pasta descartável e recusa um pedido de Lixo. O cenário `bash tests/window.sh thinking` testa o raciocínio, a resposta e a interrupção.

O cenário `bash tests/window.sh models` verifica os quatro modelos no seletor, nas definições e no histórico. O cenário `bash tests/window.sh long` testa a interrupção e o histórico. Para testar a troca entre os quatro na mesma conversa, define `ORCHARD_SWITCH=1` ao executar os testes do serviço. Para gerar uma resposta com mais de 2048 tokens, usa `ORCHARD_LONG=1`.

Para correr os testes de documentos, automação, ferramentas e modelos a partir desta pasta, usa o seguinte comando. Os valores possíveis de `ORCHARD_TEST_MODEL` são `4`, `9`, `4-heretic` e `9-abliterated`.

```sh
ORCHARD_TEST_MODEL=4 "$HOME/Library/Application Support/Orchard Works/Pilotagem/v4/mlx/bin/python" -I -B -m unittest discover -s tests -v
```

A apresentação de Markdown usa a cópia local de [markdown-it e respetiva licença](ui/markdown-it-LICENSE.txt).

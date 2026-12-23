# Orchard AI 1.3

Abre **Orchard AI** no Spotlight ou em `~/Applications/Orchard AI.app`. O primeiro pedido carrega o Qwen. Podes começar por escrever «Ajuda-me a preparar um jantar para seis pessoas. Faz primeiro duas perguntas sobre as preferências do grupo.»

## Escolher um modelo

Clica no nome do modelo no canto superior direito ou abre **Definições → Modelo local**. O Orchard guarda a tua escolha e muda de modelo quando envias a próxima mensagem. Podes manter a mesma conversa. O nome junto de cada resposta indica o modelo que a escreveu.

| Modelo | Edição | Quando escolher |
|---|---|---|
| Qwen3.5 4B | Original | Para respostas rápidas no dia a dia. |
| Qwen3.5 9B | Original | Para tarefas mais exigentes, com maior uso de memória. |
| [Qwen3.5 4B Heretic](https://huggingface.co/McG-221/Qwen3.5-4B-heretic-mlx-4Bit) | McG-221 · 2,39 GB | Para experimentar uma variante pequena com menos restrições. |
| [Qwen3.5 9B Abliterated](https://huggingface.co/lukey03/Qwen3.5-9B-abliterated-MLX-4bit) | lukey03 · 5,06 GB | Para experimentar uma variante maior com menos restrições. |

As variantes da comunidade podem recusar alguns pedidos ou cometer erros. As autorizações de pesquisa, terminal e alterações a ficheiros são controladas pelo Orchard e aplicam-se aos quatro modelos.

Todos usam MLX a 4 bits. A aplicação só mantém um modelo de cada vez e liberta-o ao fim de cinco minutos sem uso. Também podes escolher **Definições → Libertar memória**. A JUL pode manter o seu próprio processo em simultâneo.

## Raciocínio

Carrega em **Raciocínio** na barra da mensagem antes de enviar uma pergunta. O botão fica verde quando está ativo. A aplicação guarda a escolha para as próximas conversas. Carrega outra vez para voltar às respostas rápidas.

Esta opção ativa o raciocínio local do Qwen3.5 4B e 9B. Experimenta-a em problemas de lógica, cálculo ou planeamento. Pode acrescentar dezenas de segundos a cada resposta. O indicador **A raciocinar** mostra o tempo decorrido e podes interromper com **Esc**. A conversa guarda a resposta e a duração, sem o rascunho interno. Se quiseres perceber o resultado, pede «Explica os passos da solução e como posso verificá-la».

O modelo dispõe de até 1024 tokens adicionais para raciocinar antes de responder em cada chamada. Também podes ativar esta opção na pesquisa e no Agente. Operações diretas como `/terminal pwd` apresentam a confirmação sem passar pelo modelo.

## Conversar, ditar e ouvir

- **Enter** envia. **Shift + Enter** cria uma nova linha. O quadrado ou **Esc** interrompe a resposta.
- **⌘N** começa uma conversa. **⌘K** pesquisa títulos e mensagens em todos os projetos. **⌘B** recolhe a barra lateral. **⌘,** abre as definições. **⌘Q** encerra a aplicação.
- O microfone dita até 25 segundos em português de Portugal. No primeiro uso, o macOS pede acesso ao microfone. Carrega outra vez para terminar, revê a transcrição e envia. O áudio do ditado fica em memória.
- O altifalante lê a resposta em voz alta. Os outros botões permitem copiar o texto e repetir a última resposta. Usa as reticências para mudar o título ou apagar a conversa.

## Respostas longas

A resposta continua na mesma mensagem até o Qwen indicar que terminou. Para parar antes disso, usa o quadrado ou **Esc**. O texto já apresentado fica guardado. Se o modelo entrar num ciclo prolongado de repetições idênticas, o Orchard interrompe a geração e mostra um aviso.

Durante uma geração longa, o Orchard mantém o pedido e uma janela dos 16 384 tokens mais recentes na memória de atenção. O modelo pode perder pormenores das primeiras partes em respostas muito extensas. O texto completo continua disponível no histórico.

A atualização aplica-se a respostas novas. As respostas antigas ficam como foram guardadas. Se o Orchard detetar nos pedidos recentes indícios de ataque a sistemas ou furto de credenciais, mantém o limite anterior. A deteção usa expressões de texto locais e pode enganar-se.

## Trabalhar com documentos

Arrasta um ficheiro do Finder para a janela ou usa **+** ou **⌘O**. Por exemplo, anexa um PDF com texto selecionável e pede «Que datas e tarefas aparecem neste documento? Indica a passagem que justifica cada uma.»

A aplicação lê texto, código, CSV, PDF com texto, o corpo de documentos DOCX e células de XLSX. Não faz OCR nem recalcula fórmulas. Aceita até seis ficheiros por mensagem e até 20 MiB e 600 000 caracteres extraídos por ficheiro. Evita documentos com credenciais. A aplicação bloqueia alguns padrões sensíveis, mas esse filtro pode falhar.

O modelo recebe as mensagens recentes da conversa, instruções pessoais e de projeto e texto dos seis anexos mais recentes. Em documentos grandes escolhe excertos relevantes para a pergunta. Podes pedir por uma secção ou termo específico. O contexto inicial usa até 8192 tokens de entrada. Revê os resultados importantes no original.

## Criar um projeto e usar o Agente

1. Clica em **+** junto de **Projetos**. Escolhe o nome e, se quiseres, uma pasta e instruções para esse projeto. Cada conversa tem o seu histórico. As instruções do projeto aplicam-se a todas as conversas que lhe pertencem.
2. Escolhe **Conversa → Agente** na caixa de mensagem. Se ainda não houver uma pasta, podes associá-la aí. Escolhe uma pasta de trabalho específica. O Agente pode consultar automaticamente ficheiros suportados nessa pasta e subpastas.
3. Experimenta «Lê notas.txt e prepara um resumo em resumo.md». Confere o caminho e o conteúdo da proposta. Só **Criar ficheiro** ou **Aplicar alteração** grava a mudança. **Recusar** mantém o original. A edição com pré-visualização funciona para texto e código, um ficheiro de cada vez.
4. Cada escrita deve caber em 256 KiB e usar uma pasta existente. Os originais substituídos ficam em `~/Library/Application Support/Orchard AI/Backups`. Para recuperar uma versão, abre essa pasta no Finder com **⌘⇧G**, identifica o original pelo nome e data e copia-o para o projeto. As cópias são independentes da conversa.

## Internet

Carrega no globo **Internet**, escreve uma pergunta ou termos de pesquisa e envia. Também podes usar `/web Torre de Belém`. Na janela **Autorizar pesquisa na Internet?** confere os termos e os motores que os podem receber. Só **Pesquisar uma vez** inicia a consulta. O botão **Recusar** cancela. Para escolher outros termos, recusa e envia uma nova pergunta.

A aplicação consulta o Bing e, se faltarem resultados relevantes, pode consultar também o Naver. Envia os termos mostrados na confirmação, sem juntar o histórico nem os anexos. Se o Qwen propuser uma pesquisa, verifica se os termos incluem informação que preferes manter privada. Como em qualquer consulta HTTPS, o motor recebe informação de ligação, incluindo o endereço IP.

A aplicação recolhe títulos, ligações e excertos de até seis resultados. O Qwen prepara uma síntese local. Clica na seta ao lado de uma fonte para ler o excerto ou no título para abrir a página no navegador habitual. Os resultados podem estar incompletos ou desatualizados e a síntese pode conter erros. A aplicação não abre automaticamente os sites dos resultados.

## Terminal

1. Associa uma pasta de trabalho ao projeto. Para introduzir um comando literal, seleciona **Terminal** e escreve, por exemplo, `ls -lh`. Em alternativa escreve `/terminal pwd` no modo Conversa.
2. Para pedir ao Qwen que proponha o comando e explique o resultado, escolhe **Conversa → Agente** e escreve «Executa no terminal o comando pwd e explica o resultado».
3. Revê a linha completa e a pasta. **Executar uma vez** aprova toda a linha, incluindo comandos encadeados. Cada nova linha requer uma autorização própria. **Recusar** não executa nada.
4. A saída, os erros e o código de saída ficam na conversa. Podes interromper pelo quadrado ou por **Esc**. Interromper não desfaz efeitos que já ocorreram.

Cada execução abre uma sessão zsh de uma linha, sem interação, com limite de 90 segundos e até 32 KiB de saída visível. O perfil do macOS restringe as escritas à pasta autorizada e aos temporários, com rede e privilégios de administrador bloqueados. Não há sessão persistente. Comandos aprovados podem alterar ou eliminar ficheiros do projeto de forma definitiva, sem pedir uma segunda confirmação e sem criar cópias de segurança. Verifica scripts e comandos antes de aprovares. Não introduzas chaves de acesso, palavras-passe nem outros segredos.

## Organizar ficheiros e usar o Lixo

Em **Conversa → Organizar ficheiros**, escolhe uma operação e indica o caminho a partir da pasta do projeto. Podes usar o modo Agente para pedir a operação por palavras tuas. Os atalhos abaixo permitem introduzir os caminhos diretamente.

| Pedido | Efeito depois de confirmares |
| --- | --- |
| `/pasta Relatórios` | Cria uma pasta. |
| `/copiar notas.txt -> Relatórios/cópia.txt` | Mantém o original e cria uma cópia. |
| `/mover notas.txt -> resumo.txt` | Muda o nome. Se indicares outra subpasta, move o ficheiro. |
| `/lixo exemplo.zip` | Move um único ficheiro para o Lixo do Mac. |

Não uses aspas nos atalhos mesmo que o caminho tenha espaços. O destino deve estar livre e a pasta de destino já deve existir. As operações de cópia, movimento e Lixo só aceitam um ficheiro por pedido. Para recuperar um ficheiro, abre o Lixo no Finder e usa **Repor** enquanto ele lá estiver.

As opções Internet e Terminal aplicam-se à mensagem seguinte. Para desativar uma opção antes de enviar, clica nela de novo. O botão **Pesquisar** na barra lateral continua a procurar no histórico local.

## Privacidade e dados locais

O histórico, as pesquisas, os excertos, os comandos e saídas, as preferências e o texto extraído dos anexos ficam em `~/Library/Application Support/Orchard AI/Orchard.sqlite` na tua conta, sem encriptação adicional da aplicação. Apagar uma conversa também remove o texto dos anexos do respetivo histórico. Os ficheiros originais ficam na pasta onde estavam.

A interface comunica com o serviço Python por canais locais. A conversa local não requer chave de API, servidor web ou Internet. A pesquisa pública precisa de ligação. A aplicação reutiliza o Python MLX e as pastas `qwen4` e `qwen9` em `~/Library/Application Support/Orchard Works/Pilotagem/v4`. Mantém essa instalação. As duas variantes ficam separadas em `~/Library/Application Support/Orchard AI/Models`. Cada pasta inclui um ficheiro `origin.json` com a origem, a revisão e a soma de verificação dos pesos. A leitura de PDF depende do pdftotext já instalado no Mac. A app está compilada para Apple Silicon com macOS 26 ou mais recente.

## n8n opcional

A integração começa desligada. O [exemplo de contagem de palavras](n8n-exemplo.json) pode ser importado no editor local do n8n. Para ensaiar sem publicar, põe o nó **Receber texto** à escuta de um evento de teste e guarda `/webhook-test/orchard` em **Definições → Automatização local com n8n**. Na resposta a experimentar, clica no ícone do fluxo, revê o texto e confirma. O resultado aparece no nó **Contar palavras** do editor.

Para outros fluxos locais usa o caminho de um webhook POST em `127.0.0.1:5678`. A app envia só o texto da resposta selecionada no campo JSON `text`. Um fluxo pode contactar serviços externos, por isso confirma as ações configuradas no n8n. Apaga o caminho e guarda para desligar a integração.

## Código e testes

`./build.sh` compila e assina localmente `build/Orchard AI.app`. A instalação na pasta Aplicações é uma cópia independente. O modo de testes é criado com `ORCHARD_DEBUG=1 ./build.sh`. Corre `bash tests/window.sh flow` e `bash tests/window.sh reject` nessa compilação para validar a interface com dados temporários.

O cenário adicional `bash tests/window.sh internet` faz uma pesquisa de teste sobre a Torre de Belém, executa comandos numa pasta descartável e recusa um pedido de Lixo. O cenário `bash tests/window.sh thinking` testa o raciocínio, a resposta e a interrupção.

O cenário `bash tests/window.sh models` verifica os quatro modelos no seletor, nas definições e no histórico. O cenário `bash tests/window.sh long` testa a interrupção e o histórico. Para testar a troca entre os quatro na mesma conversa, define `ORCHARD_SWITCH=1` ao executar os testes do serviço. Para gerar uma resposta com mais de 2048 tokens, usa `ORCHARD_LONG=1`.

Para correr os testes de documentos, automação, ferramentas e modelos a partir desta pasta, usa o seguinte comando. Os valores possíveis de `ORCHARD_TEST_MODEL` são `4`, `9`, `4-heretic` e `9-abliterated`.

```sh
ORCHARD_TEST_MODEL=4 "$HOME/Library/Application Support/Orchard Works/Pilotagem/v4/mlx/bin/python" -I -B -m unittest discover -s tests -v
```

A apresentação de Markdown usa a cópia local de [markdown-it e respetiva licença](ui/markdown-it-LICENSE.txt).

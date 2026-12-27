# Voz e atalhos no Orchard AI

Abre **Ferramentas → Voz e atalhos** ou usa **+ → Ferramentas** junto à mensagem. As integrações são opcionais. A voz e as gravações são tratadas no computador.

## Preparar uma pergunta sem sair do que estás a fazer

Escolhe **Acesso rápido** para abrir uma janela flutuante. Se quiseres abri-la sobre outras aplicações, ativa **Atalho global**. A combinação é **⌥ Espaço** no Mac e **Ctrl + Shift + Espaço** no Windows e no Linux. Esta opção termina ao bloquear o cofre ou sair da aplicação. O Orchard tem de continuar em execução. Se o sistema reservar o atalho ou o ambiente gráfico o bloquear, usa o botão no painel.

1. Copia a seleção na aplicação de origem, abre a janela flutuante e cola o texto.
2. Escolhe **Perguntar**, **Explicar**, **Corrigir**, uma das traduções ou **Resumir**.
3. Clica em **Preparar no Orchard**. Confere o projeto, revê o texto e escolhe **Juntar ao rascunho**. A mensagem só segue quando carregares em **Enviar**.

O painel aceita até 11 500 caracteres. Se a conversa atual tiver ferramentas ativas, podes copiar o resultado e mudar para uma conversa normal.

### Serviços no Mac

Também podes selecionar texto e escolher **Serviços → Perguntar ao Orchard AI** na aplicação de origem. No Finder, seleciona até seis ficheiros locais e usa **Serviços → Anexar ao Orchard AI**. Confere os anexos no rascunho antes de enviar. A presença dos serviços depende da aplicação de origem e da configuração do macOS. Se um serviço não aparecer, procura-o em **Definições do Sistema → Teclado → Atalhos de teclado → Serviços**.

## Analisar uma região do ecrã

Em **Capturar região**, escolhe **Selecionar região**. No Mac, arrasta sobre a parte a capturar ou prime **Esc** para cancelar. A imagem temporária é apagada após a leitura. O sistema pode pedir autorização para gravar o ecrã.

No Windows e no Linux, confirma a captura do ecrã onde está a janela. A pré-visualização completa fica em memória durante o recorte. Arrasta sobre a região e escolhe **Anexar região**. Só o recorte segue para o rascunho. Alguns ambientes gráficos limitam a captura. Podes sempre colar uma imagem no Orchard.

Confere a miniatura e retira o anexo se contiver informação privada. Ao enviar, o Orchard trata a imagem como os outros [anexos da conversa](Começar.md#ler-uma-imagem-ou-digitalização).

## Conversar por voz

Começa numa conversa normal, sem ferramentas, equipas ou rascunhos pendentes. Termina primeiro uma eventual sessão do Orchard Remote. Seleciona **Conversa por voz → Autorizar e iniciar**. Se o sistema pedir acesso ao microfone, confirma apenas se quiseres usá-lo.

- Fala durante até 25 segundos. Uma pausa conclui a frase. Também podes escolher **Terminei**.
- A frase transcrita é enviada automaticamente ao modelo local e guardada no histórico desta conversa. O áudio da gravação é descartado. O Orchard desliga o microfone enquanto prepara e lê a resposta. Depois volta a escutar.
- Usa **Parar voz** ou **Esc** para interromper a escuta e a leitura. Sair da janela também termina a sessão. Uma resposta em curso pode continuar a ser preparada. Para a interromper, usa o botão de paragem da conversa.
- Se não detetar voz, o Orchard termina a escuta após cerca de 12 segundos. Cada sessão dura no máximo 10 minutos.

Escolhe um ambiente privado e verifica o volume. Para rever cada frase antes do envio, usa o **microfone** junto à mensagem. No Mac é necessário o ditado local em português de Portugal. No Windows, ativa uma voz do sistema. No Linux, a leitura usa o pacote espeak-ng.

## Transcrever uma gravação

Seleciona **Transcrever gravação → Escolher e transcrever** e abre um áudio ou vídeo local que tenhas autorização para transcrever. O limite é de 15 minutos e 500 MiB no Mac ou 100 MiB no Windows e no Linux. O formato tem de ser compatível com o leitor da plataforma. Se houver problemas, experimenta um ficheiro WAV com voz em português.

O texto aparece para revisão. Podes editá-lo, copiá-lo integralmente ou juntar uma parte ao rascunho. Cada mensagem aceita até 12 000 caracteres, incluindo o texto anterior. O ficheiro de áudio ou vídeo original fica no local de origem.

## Enviar para aplicações do Mac

Cada uma destas operações pede uma confirmação própria. O macOS pode pedir permissões adicionais. Confirma a conta que usas nas Notas e no Calendário, pois os dados podem sincronizar com outros dispositivos.

- **Criar nota** abre o texto do rascunho para edição e cria uma nota na conta predefinida.
- **Criar evento** permite confirmar o título, a data, a hora local e a duração. O Orchard pede acesso de escrita para adicionar o evento ao calendário predefinido.
- **Executar atalho** abre um atalho existente da Apple pelo nome exato. A conversa fica no Orchard. Revê o atalho na app Atalhos antes de autorizar, incluindo as suas ligações externas e alterações a dados. O Orchard confirma a entrega do pedido à aplicação. Confere o resultado na app Atalhos.

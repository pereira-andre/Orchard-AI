# Ferramentas do Orchard

Abre **Ferramentas** na barra lateral. Confirma o projeto no topo antes de começar. A pesquisa neste painel encontra nomes e excertos dos anexos de conversas desse projeto. Usa a Biblioteca para pesquisar nos livros e documentos que adicionaste lá.

## De uma resposta a um ficheiro

1. Clica no lápis sob a resposta ou abre **Área de trabalho** para começar em branco.
2. Escolhe **Editar**, **Pré-visualizar** ou **Comparar** para rever as alterações face ao texto inicial.
3. Escolhe o formato, dá um nome ao documento e usa **Guardar como…**. Confirma o destino. Se o projeto não tiver pasta, escolhe a localização no diálogo do sistema. Usa outro nome se o ficheiro já existir.

| Formato | Como preparar o conteúdo |
| --- | --- |
| Word | Usa títulos com # e separa os parágrafos por linhas. |
| Excel ou CSV | Põe os nomes das colunas na primeira linha. Exemplo de cabeçalho `Produto;Preço` e linha seguinte `Maçã;1,45`. A folha contém valores. |
| PowerPoint | Separa diapositivos com uma linha `---`. Mantém os títulos e os pontos curtos. |
| PDF | O relatório usa o alfabeto ocidental. Para emojis ou outros alfabetos usa Word ou Markdown. |
| Markdown ou texto | Conserva o texto para continuar a trabalhar noutra aplicação. |
| HTML ou SVG | A pré-visualização limita os elementos permitidos. O ficheiro conserva o código original. Revê-o antes de o abrir fora do Orchard, onde pode executar código ou pedir recursos à rede. |
| Mermaid | Escreve uma ligação por linha, por exemplo `A[Receber] --> B[Rever]`. A pré-visualização cobre fluxos simples. Guarda a fonte em .mmd. |

O editor aceita até 120 000 caracteres. Guarda o trabalho antes de fechar. A pré-visualização é indicativa, sobretudo para folhas, diapositivos e gráficos.

## Uma regra para faturas

1. Associa ao projeto uma pasta de trabalho. Cria dentro dela uma pasta chamada Entrada e coloca lá duas faturas de teste com texto legível.
2. Em **Ferramentas → Regras do projeto**, cria uma regra. Escolhe **Extrair valores de faturas**, escreve `Entrada` e escolhe **Uma vez, agora** e **Aviso e Excel**.
3. Em **Rever autorização**, confere os acessos e o destino. Se quiseres organizar as faturas, a opção de arquivo cria cópias em pastas por ano e mês. Os originais ficam na Entrada.
4. Seleciona **Autorizar e ativar**. Consulta o histórico e compara o resultado com os originais antes de o usar. A deteção usa rótulos e valores em euros no texto disponível. Digitalizações sem texto, documentos protegidos e totais ambíguos podem exigir revisão manual.

Também podes procurar duplicados por conteúdo, obter excertos de documentos, comparar resultados de uma pesquisa pública ou ler texto de uma página HTTPS. Para regras sobre pastas, escolhe até 50 documentos diretamente na pasta indicada. Os relatórios usam regras locais e excertos. Uma pesquisa envia os termos ao serviço de pesquisa e uma consulta de página contacta o site autorizado. Evita dados confidenciais. Um site com autenticação ou que só apresenta o conteúdo depois de executar JavaScript pode não devolver texto útil.

Para repetir, escolhe um intervalo a partir de 15 minutos, uma hora diária ou uma data semanal. A condição de texto filtra os resultados. **Só novidades** compara com a verificação anterior. A autorização abrange as execuções previstas, incluindo novas entradas na pasta indicada. Revoga a regra para parar. Após três erros consecutivos a regra fica em pausa. O histórico mantém até dez execuções por regra.

Os agendamentos precisam do computador ligado, do Orchard em execução e do cofre desbloqueado. Para fechar a janela e manter as tarefas, vê **Automatizações → Segundo plano e notificações**. Sair da aplicação termina o serviço.

## Atividade e permissões

Consulta os acessos no projeto e abre a respetiva ferramenta para os alterar. Cada pedido de terminal exige autorização individual. O histórico local conserva até 200 eventos no conjunto dos projetos e dados para desfazer até 20 operações compatíveis. Podem incluir nomes, caminhos e a versão anterior de um texto.

**Desfazer** mostra a ação inversa antes da confirmação. Por exemplo, uma exportação na pasta do projeto pode ser movida para o Lixo. O Orchard recusa a reposição quando o destino mudou. A execução de comandos, a gravação no diálogo do sistema e o envio para o Lixo ficam fora desta função. Limpar o histórico remove também os dados de reversão associados. Para recuperação mais ampla, consulta [Manutenção](Guia-Manutencao.md).

## Guardian

Ao ativá-lo, revê a referência inicial de processos, rede e arranque deste computador. As comparações periódicas decorrem durante a sessão. Uma aplicação atualizada também pode criar diferenças. Lê o aviso, identifica a alteração e só depois aceita uma nova referência. O Guardian observa e explica diferenças locais. Continua a usar as proteções do sistema.

## Orchard Remote

Usa um computador e um telemóvel teus numa rede privada de confiança. O Remote começa desligado. Não abras a porta do router para a Internet.

1. Abre o projeto e escolhe **Ferramentas → Orchard Remote**. Seleciona o endereço IPv4 privado do computador e a ligação HTTPS.
2. Escolhe as permissões individualmente. **Conversar** cria uma conversa própria guardada no projeto. Podes também autorizar a leitura dos documentos ativos, a consulta de avisos e pausa de agentes ou a decisão sobre pedidos de pesquisa, escrita e organização de ficheiros. O telemóvel não recebe o histórico das outras conversas, o terminal, o Lixo ou a instalação de software.
3. Clica em **Autorizar e ligar**. Abre no telemóvel o endereço mostrado na aplicação. O servidor usa a porta 8443 na interface escolhida. Confirma o certificado antes de introduzir o código de utilização única. Tens cinco minutos e cinco tentativas.
4. No fim, encerra a ligação. A sessão admite um dispositivo e dura até oito horas. Bloquear o cofre ou sair da aplicação termina o acesso. A chave fica em memória no navegador. Se recarregares a página, termina a sessão no computador e inicia outra.

### Escolher o certificado

- **Rede privada** cria um certificado temporário. Compara a impressão digital SHA-256 apresentada no computador com a do certificado apresentado ao telemóvel. Se o navegador não permitir a verificação ou os valores diferirem, interrompe a associação e usa um certificado de confiança.
- **Certificado próprio** usa os ficheiros cert.pem e key.pem na subpasta Remote dos dados do Orchard. O certificado deve corresponder ao IP escolhido e ser de confiança no dispositivo. Protege a chave privada.
- **Tailscale** aparece quando o programa é detetado. Requer os dois dispositivos ligados à rede privada e [HTTPS configurado](https://tailscale.com/docs/how-to/set-up-https-certificates). A emissão pode tornar público o nome DNS do computador nos registos de transparência. Consulta a [documentação do cliente](https://tailscale.com/docs/reference/tailscale-cli) antes de autorizar.

Mantém a página aberta para receber atualizações. Os avisos no navegador dependem da plataforma, das permissões e da ligação. Os pedidos de aprovação mostram os detalhes da operação. Confirma sempre o conteúdo e o destino.

Para explorar as restantes ferramentas, consulta [Conversas e equipa](Guia-Conversas.md) e [Voz e atalhos](Guia-Acessos.md).

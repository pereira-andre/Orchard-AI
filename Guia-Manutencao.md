# Manutenção do Orchard AI

Abre **Ferramentas → Manutenção** no computador. Os quatro separadores permitem guardar cópias, atualizar a aplicação, verificar o espaço ocupado e diagnosticar problemas. O painel exige a janela aberta e o cofre desbloqueado. A pesquisa de versões e os agendamentos vêm desligados.

## Guardar uma cópia

1. Em **Cópias**, escolhe **Criar cópia**.
2. Com o cofre ativo, a cópia usa a palavra-passe atual do cofre. Se ainda não o ativaste, escolhe e confirma uma palavra-passe com pelo menos 12 caracteres para proteger o ficheiro.
3. Confirma **Criar cópia**. Usa **Abrir pasta de cópias** para localizar o ficheiro `.orchardbak`.
4. Guarda também uma cópia noutro dispositivo privado para poderes recuperar os dados se perderes o computador.

Guarda a palavra-passe num local seguro. Mudar a palavra-passe do cofre só afeta as cópias criadas daí em diante. O Orchard não consegue recuperar uma palavra-passe esquecida.

A cópia encriptada contém a base local, incluindo conversas, memórias, anexos guardados, imagens, biblioteca e registos das automatizações. Pode conter caminhos e outros dados privados. Guarda em separado os modelos, o código e os ficheiros das pastas associadas, os documentos originais e os ficheiros exportados. A cópia não é enviada para a Internet.

### Agendar

Em **Cópias automáticas → Configurar**, escolhe uma hora, seis horas, um dia ou uma semana. A opção cria uma primeira cópia e conserva as sete cópias automáticas mais recentes geradas nesta instalação. As cópias manuais e de recuperação ficam disponíveis até as apagares.

- **Com cofre ativo**, o agendamento mantém-se entre sessões enquanto usares a proteção.
- **Sem cofre**, a chave temporária mantém-se em memória durante a sessão. Ao sair, tens de configurar outra vez.
- O computador precisa de estar acordado e a aplicação em execução e desbloqueada. Para permitir agendamentos com a janela fechada, ativa **Automatizações → Segundo plano e notificações → Continuar ao fechar a janela**.

Para parar, escolhe **Desligadas → Guardar**. Para eliminar uma cópia individual, confere o nome e escolhe **Apagar**. O ficheiro é eliminado permanentemente depois de confirmares.

## Restaurar ou migrar entre computadores

Instala o Orchard nos dois computadores. Usa a mesma versão para a transferência entre macOS, Windows e Linux. A opção de restauro substitui o histórico do destino e não junta os dois perfis.

1. Cria uma cópia na origem e transporta apenas o ficheiro `.orchardbak` por um meio privado. Guarda uma cópia do destino em separado.
2. No destino, abre **Ferramentas → Manutenção → Cópias → Abrir pasta de cópias**, coloca lá o ficheiro e escolhe **Atualizar lista**. Mantém o nome original.
3. Escolhe **Rever**, introduz a palavra-passe da cópia e clica em **Desbloquear e verificar**. Confere o nome do ficheiro, o número de projetos, as conversas e os agentes. Só uses cópias tuas de confiança.
4. Se estiver tudo correto, introduz novamente a palavra-passe da cópia e escolhe **Substituir e bloquear**. A revisão vale três minutos. Se cancelares antes desta confirmação, o histórico mantém-se.
5. O Orchard guarda uma cópia de recuperação com o prefixo `Anterior-` antes de substituir o histórico. Se o cofre do destino já estava ativo, mantém a palavra-passe desse cofre. Se estava desligado, ativa a proteção com a palavra-passe da cópia importada. A cópia de recuperação usa a mesma proteção do cofre de destino.
6. Desbloqueia o Orchard. Confere as conversas, os documentos e as memórias. Volta a associar cada pasta nas definições do projeto e revê as tarefas antes de as reativares.

Para voltar atrás, usa **Rever** na cópia `Anterior-` correspondente. O restauro transfere também favoritos e instruções guardadas. Por privacidade, deixa os agentes em pausa e exclui rascunhos, fluxos, histórico de autorizações e ações de desfazer, dados de ligações remotas, testes de modelos e preferências específicas do equipamento. Os caminhos e acessos às pastas não são reativados. Se necessário, reconfigura o modelo local.

É preciso conseguir abrir a aplicação e desbloquear o cofre atual antes de restaurar. O formato tem os limites do cofre local, até 160 MiB de dados e até 128 MiB para a ativação inicial no destino. Confirma o espaço livre antes de começar.

## Atualizar pelo GitHub

Em **Atualizações**, escolhe **Procurar atualizações**. O Orchard consulta a versão estável mais recente do repositório público `pereira-andre/Orchard-AI`. O GitHub recebe o pedido e o teu endereço IP. As conversas, ficheiros e cópias do histórico permanecem no computador.

- Se a [GitHub CLI](https://cli.github.com/) já estiver instalada e autenticada com acesso ao repositório, deixa o campo de acesso em branco. Podes autorizar **Pesquisa diária** para verificar a versão automaticamente enquanto a aplicação estiver em execução e desbloqueada.
- Sem GitHub CLI, introduz um [token de acesso específico do repositório](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) com a permissão de leitura de **Contents**. O Orchard usa-o apenas para a operação atual. Para transferir, volta a introduzi-lo.

Se houver uma atualização, confere o nome do pacote, o tamanho e a soma SHA-256. Escolhe **Transferir e verificar**. O Orchard compara os bytes recebidos com a soma da [release no GitHub](https://github.com/pereira-andre/Orchard-AI/releases) e volta a verificar o pacote antes da instalação. A origem de confiança é o repositório público. A soma de integridade não é uma assinatura de distribuição independente.

Faz uma cópia manual, termina as tarefas e guarda os rascunhos. Escolhe **Rever instalação → Instalar agora**. Se passarem mais de 15 minutos, volta a pesquisar a versão e a verificar o pacote.

| Sistema | Concluir a instalação | Recuperar a aplicação anterior |
| --- | --- | --- |
| Mac Apple Silicon | Usa a aplicação instalada em `~/Applications/Orchard AI.app`. A assinatura local também é verificada. Sai com **⌘Q** e volta a abrir imediatamente. | A versão anterior é preservada. Se o novo arranque não se confirmar em três minutos após saíres, o supervisor tenta repor a aplicação anterior. Consulta também [Como recuperar](Começar.md#como-recuperar). |
| Windows x64 | A instalação abre a nova pasta portátil. Sai da aplicação atual com **Ctrl+Q** e abre `OrchardAI.exe` na nova pasta. | Sai e volta a abrir a pasta portátil anterior. |
| Linux x64 | Sai da versão atual com **Ctrl+Q** e abre o executável `OrchardAI` na pasta nova. | Sai e volta a usar o executável da pasta anterior. |

O histórico é independente da aplicação. Antes de voltares a uma versão anterior, verifica se é compatível com os teus dados e com o cofre. Se for preciso, repõe uma cópia da mesma versão.

## Espaço e diagnóstico

**Espaço** apresenta o espaço livre, o tamanho da base, o consumo estimado de imagens, mensagens e documentos, as cópias e os modelos. Os dados por categoria podem sobrepor-se. Usa os atalhos da galeria, biblioteca e cópias para rever cada elemento. **Compactar** reorganiza páginas vazias do histórico. **Limpar** remove apenas os ficheiros temporários de atualização com mais de um dia.

**Diagnóstico** verifica o histórico, a disponibilidade da proteção, o motor local e componentes opcionais. **Reparar índices** reconstrói os índices da base e liberta o modelo em memória. Em Windows e Linux abre **Modelos e componentes** para rever o assistente de instalação. No Mac, se faltar um componente compatível, **Rever dependências** apresenta os comandos de instalação disponíveis. Confere-os antes de autorizar o acesso à Internet. A instalação de libsodium exige Homebrew e a do MLX exige o ambiente Python do Orchard. Reabre a aplicação e escolhe **Voltar a verificar**.

[Voltar à apresentação do Orchard](README.md) · [Guia do Mac](Começar.md) · [Guia do Windows e Linux](desktop/README.pt.md)

# Escolher e gerir modelos no Orchard AI 3.1

Clica no nome do modelo no canto superior direito. Escolhe um modelo para a próxima mensagem ou abre **Gerir modelos**. Também podes ir a **Definições → Modelos → Gerir modelos**. Podes mudar a meio de uma conversa e conservar o histórico.

## Encontrar um modelo instalado

- Em **Instalados**, pesquisa por nome, família ou capacidade. Clica em **Usar** para guardar a escolha. Se só aparecer um modelo e for diferente do atual, basta premir **Enter**.
- O alfinete fixa um favorito no topo do menu rápido. O olho oculta o modelo desse menu e mantém os ficheiros. Usa o filtro **Ocultos** para o voltar a mostrar. Para ocultar o modelo em uso, escolhe outro primeiro.
- **Atualizar lista** volta a procurar modelos no computador. No Mac podes filtrar por **MLX** ou **Ollama**.

Em **Desempenho e recursos**, compara até oito modelos instalados com o mesmo pedido de teste. Para respostas curtas, observa o tempo até ao primeiro texto. Para respostas longas, compara também os tokens por segundo. O tamanho em disco e a memória necessária durante a conversa são medidas diferentes.

**Automático** escolhe por mensagem entre os Qwen3.5 originais reconhecidos. No Mac usa os modelos MLX 4B e 9B. No Windows e Linux usa os tamanhos compatíveis do Ollama. Escolhe manualmente as restantes famílias. Ocultar um modelo só altera o menu rápido.

## Obter outro modelo com o Ollama

1. No Windows ou Linux, usa **Preparar o Orchard** ou **Configurar Ollama** para rever e autorizar a configuração. No Mac o Ollama é opcional. **Obter Ollama** abre a [página de transferência](https://ollama.com/download/mac). Depois de o instalar, abre o Ollama e atualiza a lista no Orchard.
2. Em **Catálogo**, pesquisa por utilização ou escreve a etiqueta exata, por exemplo `llama3.2:3b`. Também podes indicar `autor/modelo:versão` para um modelo da comunidade. Se omitires a versão, o Ollama usa `latest`.
3. Clica em **Obter**. Confere a origem, a licença e o espaço disponível. Os tamanhos são estimativas e podem ser desconhecidos. Só **Autorizar e transferir** inicia a transferência pela Internet.
4. Em **Instalados**, clica em **Usar**. Se cancelares a transferência, atualiza a lista para confirmar o resultado.

O catálogo reúne sugestões locais. O gestor consulta o Ollama neste computador. Depois de obteres o modelo, podes conversar offline com o motor em execução. A lista inclui modelos de conversa locais verificados. Se o modelo faltar, confirma que o Ollama está aberto e atualiza a lista.

Quando o Ollama indica as capacidades, pesquisa **Visão** para analisar imagens, **Ferramentas** para o Agente e o Programador ou **Raciocínio** para o modo correspondente.

O botão do Lixo aparece quando o Orchard consegue verificar a versão a remover. **Remover do Ollama** afeta todas as aplicações que usam o mesmo motor. As conversas mantêm-se. Os ficheiros partilhados podem continuar no disco.

## Adicionar uma pasta MLX no Mac

Em **Instalados → Adicionar MLX → Abrir pasta**, coloca cada modelo de confiança numa subpasta própria de `~/Library/Application Support/Orchard AI/Models`. Por exemplo, usa `Models/MeuLlama/`. Mantém as pastas existentes e clica em **Atualizar lista**.

Usa uma variante MLX de texto compatível de Llama, Mistral, Qwen 2 ou 3, Gemma ou Phi 3. A pasta precisa de pesos `.safetensors`, `config.json`, `tokenizer.json`, `tokenizer_config.json` e um modelo de conversa em `chat_template.jinja` ou na configuração do tokenizador. Evita atalhos e modelos com código externo.

Os modelos MLX adicionados desta forma destinam-se ao modo **Conversa**, sem ferramentas nem raciocínio opcional. Nas imagens recebem apenas o texto reconhecido. Para interpretar os píxeis, escolhe um Qwen3.5 MLX original ou um modelo Ollama com visão.

# Orchard AI 1.4

Edição de vários ficheiros numa cópia isolada, testes locais, duas tentativas de correção, compilação e aprovação separada para instalar. Inclui recuperação do código e da aplicação.

Mac com Apple Silicon e macOS 26 ou posterior. É necessária a instalação local de Python, MLX e modelos Qwen. Os pacotes não incluem os pesos dos modelos, as conversas ou os dados pessoais.

[Guia de utilização](Começar.md) · [Prompt editável do Programador](Resultados/Prompt-SDD-Orchard.txt) · [Todas as releases](https://github.com/pereira-andre/Orchard-AI/releases)

### Desenvolver o próprio Orchard

Escolhe **Conversa → Desenvolver o Orchard AI**. Se a pasta do código estiver noutro local, associa a pasta manualmente e seleciona **Programador**. Podes guardar as instruções do prompt nas definições desse projeto e escrever apenas o que queres mudar.

**Testar e compilar** verifica o código atual sem pedir alterações ao modelo. Para uma mudança proposta pelo modelo revê os testes e as diferenças antes de aplicar. A instalação tem uma confirmação própria. Depois de instalar a partir do Programador, fecha e reabre a app em três minutos para confirmar o arranque.

**Definições → Recuperação do Programador** permite repor o código e a app separadamente. Se a app não abrir, fecha-a e usa `~/Library/Application Support/Orchard AI/Repor Orchard.command`, quando disponível.

## Versões disponíveis

| Release | Destaque | Pacote para Mac |
|---|---|---|
| [1.4](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.4) | Modo Programador | [Orchard-AI-1.4.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.4/Orchard-AI-1.4.zip) |
| [1.3](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.3) | Respostas longas | [Orchard-AI-1.3.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.3/Orchard-AI-1.3.zip) |
| [1.2](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.2) | Quatro modelos locais | [Orchard-AI-1.2.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.2/Orchard-AI-1.2.zip) |
| [1.1](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.1) | Raciocínio e ferramentas | [Orchard-AI-1.1.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.1/Orchard-AI-1.1.zip) |
| [1.0](https://github.com/pereira-andre/Orchard-AI/releases/tag/v1.0) | Primeira versão local | [Orchard-AI-1.0.zip](https://github.com/pereira-andre/Orchard-AI/releases/download/v1.0/Orchard-AI-1.0.zip) |

## Recuperar uma versão

1. Fecha o Orchard AI com **⌘Q**. Guarda uma cópia da app atual e da pasta `~/Library/Application Support/Orchard AI` antes de abrir uma versão antiga. As versões partilham a base de dados local.
2. Escolhe uma versão em [Releases](https://github.com/pereira-andre/Orchard-AI/releases) e descarrega **Orchard-AI-1.x.zip** e **SHA256SUMS.txt**. Os ficheiros “Source code” contêm o código do projeto. Para usar a aplicação, escolhe o ZIP com o nome Orchard-AI.
3. Para verificar o pacote, executa `shasum -a 256 Orchard-AI-1.*.zip` na pasta da transferência e compara o valor do ZIP escolhido com a linha correspondente em SHA256SUMS.txt.
4. Descomprime o ZIP. Guarda a versão atual fora de `~/Applications` e copia **Orchard AI.app** para essa pasta. Abre a app e confirma o modelo, uma conversa e a função que precisas. Se houver problemas, fecha-a e repõe a cópia anterior.

As aplicações têm assinatura local. Se o macOS impedir a abertura de um pacote descarregado, usa a cópia local de confiança ou recompila o código da versão pretendida. A reposição da app mantém o código do projeto inalterado.

## Código desta versão

Inclui o código e os testes da versão 1.4. O pacote foi instalado e o arranque confirmado no Mac. A recompilação produziu os mesmos ficheiros.

Com as ferramentas de compilação do Xcode instaladas, executa `./build.sh` na raiz do projeto. A aplicação compilada fica em `build/Orchard AI.app`.

## Manter o histórico

O arquivo local de releases deste Mac fica em `Resultados/Releases/`. As pastas de compilação, os ZIPs e os registos de execução ficam fora do controlo de versões.

Para publicar uma fase nova, confirma primeiro a versão e o número da compilação em `Info.plist`. Testa a aplicação, revê as alterações, cria um commit e uma etiqueta nova. Publica o ZIP da app e as somas de verificação numa release com a mesma etiqueta. Preserva as etiquetas anteriores para permitir a recuperação.

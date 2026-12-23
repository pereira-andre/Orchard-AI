# Orchard AI 1.2

Catálogo com as variantes 4B Heretic e 9B Abliterated, deteção dos modelos instalados e indicação do modelo usado em cada resposta.

Mac com Apple Silicon e macOS 26 ou posterior. É necessária a instalação local de Python, MLX e modelos Qwen. Os pacotes não incluem os pesos dos modelos, as conversas ou os dados pessoais.

## Versões disponíveis

| Release | Destaque | Pacote para Mac |
|---|---|---|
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

Recuperei Python, interface e recursos da aplicação original e usei Mac.swift e build.sh da versão 1.3. A recompilação reproduziu todos os ficheiros da app original, byte a byte. A bateria de testes da época não estava no arquivo.

Com as ferramentas de compilação do Xcode instaladas, executa `./build.sh` na raiz do projeto. A aplicação compilada fica em `build/Orchard AI.app`.

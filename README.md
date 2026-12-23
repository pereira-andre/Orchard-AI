# Orchard AI 1.3

Geração contínua, janela de atenção com os 16 384 tokens mais recentes e deteção de repetições prolongadas.

Mac com Apple Silicon e macOS 26 ou posterior. É necessária a instalação local de Python, MLX e modelos Qwen. Os pacotes não incluem os pesos dos modelos, as conversas ou os dados pessoais.

## Versões disponíveis

| Release | Destaque | Pacote para Mac |
|---|---|---|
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

Inclui o código e os testes arquivados antes da atualização. O pacote foi recuperado da versão 1.3 instalada neste Mac. A recompilação produziu os mesmos ficheiros.

Com as ferramentas de compilação do Xcode instaladas, executa `./build.sh` na raiz do projeto. A aplicação compilada fica em `build/Orchard AI.app`.

# Quarteirão Zero no Coolify

Esta pasta é o site inteiro: o jogo (`site/`), o servidor da sala (`servidor.py`) e a receita para o Coolify (`Dockerfile`).

## Subir

1. Coloque o conteúdo desta pasta em um repositório **privado** no GitHub. Privado porque o jogo tem o seu rosto.
2. No Coolify, abra o projeto, crie um recurso novo e escolha repositório privado do GitHub (com GitHub App ou deploy key).
3. Em **Build Pack**, escolha **Dockerfile**. Em **Ports Exposes**, coloque `8000`.
4. Em **Domains**, coloque o endereço com https, por exemplo `https://jogo.seudominio.com`. O domínio precisa apontar para o IP da VPS.
5. Em **Environment Variables**, crie `SENHA` com a senha que você quiser para o site.
6. Clique em **Deploy** e abra o endereço.

Use uma réplica só: a sala fica na memória do servidor.

## Como funciona

- Existe uma sala só, sempre aberta. Quem abre o endereço digita a senha, escolhe o boneco e clica em **Entrar**.
- O menu mostra um link de convite. Quem abre esse link entra no site sem senha. Ele só muda se a `SENHA` mudar.
- Quando a primeira pessoa entra, começa a contagem para a onda 1. Quem entra durante a contagem nasce junto.
- Quem entra com uma onda em andamento assiste aos outros e nasce no começo da onda seguinte.
- Se todos caírem, a contagem recomeça sozinha e a partida volta para a onda 1. Quando a sala fica vazia, também.
- Um novo deploy ou reinício derruba a partida. Quem estava jogando volta para a sala sozinho, na onda 1.
- A primeira visita baixa cerca de 24 MB. Nas seguintes, o navegador já tem quase tudo guardado.

## Variáveis

| Nome | Para que serve | Padrão |
| --- | --- | --- |
| `SENHA` | senha do site | sorteada a cada início e mostrada nos logs |
| `MAX_JOGADORES` | limite de jogadores na sala (até 8) | 8 |
| `CONTAGEM` | segundos de contagem antes da onda 1 (3 a 120) | 15 |
| `PORT` | porta interna | 8000 |

Se o site não abrir depois do deploy, confira nos logs se aparece "no ar na porta 8000" e se o Ports Exposes está igual.

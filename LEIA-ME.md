# Quarteirão Zero no Coolify

Esta pasta é o site inteiro: o jogo (`site/`), o servidor das salas (`servidor.py`) e a receita para o Coolify (`Dockerfile`).

## Subir

1. Coloque o conteúdo desta pasta em um repositório **privado** no GitHub. Privado porque o jogo tem o seu rosto.
2. No Coolify, abra o projeto, crie um recurso novo e escolha repositório privado do GitHub (com GitHub App ou deploy key).
3. Em **Build Pack**, escolha **Dockerfile**. Em **Ports Exposes**, coloque `8000`.
4. Em **Domains**, coloque o endereço com https, por exemplo `https://jogo.seudominio.com`. O domínio precisa apontar para o IP da VPS.
5. Em **Environment Variables**, crie `SENHA` com a senha que você quiser para o site.
6. Clique em **Deploy** e abra o endereço.

Use uma réplica só: as salas ficam na memória do servidor.

## Como funciona

- Quem abre o endereço digita a senha e escolhe **Criar sala** ou **Jogar sozinho**.
- Quem recebe o link de uma sala entra direto, sem senha.
- Ao criar a sala, você escolhe o limite: de 2 a 8 jogadores, contando você. Uma sala vazia some depois de 10 minutos.
- Um novo deploy ou reinício fecha as salas abertas.
- A primeira visita baixa cerca de 24 MB. Nas seguintes, o navegador já tem quase tudo guardado.

## Variáveis

| Nome | Para que serve | Padrão |
| --- | --- | --- |
| `SENHA` | senha do site | sorteada a cada início e mostrada nos logs |
| `MAX_SALAS` | quantas salas podem existir ao mesmo tempo | 20 |
| `MAX_JOGADORES` | o maior limite que dá para escolher ao criar uma sala (2 a 8) | 8 |
| `PORT` | porta interna | 8000 |

Se o site não abrir depois do deploy, confira nos logs se aparece "no ar na porta 8000" e se o Ports Exposes está igual.

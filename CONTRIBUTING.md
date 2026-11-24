# Como contribuir

Obrigado pelo interesse! Este projeto nasceu como MVP acadêmico e segue aberto a melhorias.

## Passo a passo

1. Faça um *fork* e crie uma *branch* para a sua mudança.
2. Rode `python -m pytest` no backend, e `npm run lint` e `npm run build` no frontend.
3. Use mensagens de commit no padrão `feat:`, `fix:`, `docs:`, `chore:` e `style:`.
4. Abra um *pull request* explicando o que mudou e por quê.

## Antes de abrir o pull request

- Rode os testes e o lint (veja [`docs/testes-e-qualidade.md`](docs/testes-e-qualidade.md)).
- Nunca envie dados reais de clientes, fotos de atendimentos reais, arquivos `.env` ou modelos de treino originais. O `.gitignore` já protege esses caminhos.
- Descreva no pull request o que mudou e por quê.

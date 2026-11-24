# Exemplos para testar a IA

Seis casos de teste prontos para cadastrar no sistema e analisar com a IA. Servem para conhecer o fluxo (cadastro, análise, decisão do analista) sem usar dados de clientes.

## O que há em cada pasta

| Arquivo | Conteúdo |
|---|---|
| `relato.txt` | Relato fictício do técnico, para colar no campo de relato |
| `dados.txt` | Código da motobomba, OP, cliente e RAT fictícios, tipo de falha esperado e o que o caso deve mostrar |
| `etiqueta.png` | Etiqueta **fictícia**, com a tarja "IMAGEM FICTÍCIA" |
| `avaria_1.jpg`, `avaria_2.jpg` | Fotos de avaria reais, usadas com autorização da empresa parceira, sem metadados e recortadas quando necessário |

Os casos estão **fora do treino** dos modelos. Veja o resumo de cada um em [INDICE.md](INDICE.md).

## Antes de começar

Siga o [README principal](../README.md): banco criado e migrado, tipos de falha cadastrados (`python seed_dev.py`), um usuário analista ou administrador, a API e o frontend rodando e o CLIP baixado (passo a passo no [README principal](../README.md#-testando-a-ia-com-os-exemplos), seção "Testando a IA com os exemplos"; detalhes da IA em [docs/inteligencia-artificial.md](../docs/inteligencia-artificial.md)). Sem o CLIP, a análise responde "IA indisponível" e o resto do sistema funciona normalmente.

## Passo a passo

1. Entre no sistema com um usuário analista ou administrador.
2. Abra **Nova ocorrência** e digite o **código da motobomba** e a **OP** do `dados.txt`. Clique em **Verificar motobomba**.
3. Informe o cliente, o número da RAT (opcional) e cole o texto do `relato.txt`.
4. Anexe `etiqueta.png` como **foto da etiqueta** e as `avaria_N.jpg` como **fotos de avaria**.
5. Salve, abra a ocorrência e clique em **Analisar com IA**.
6. Compare o resultado com o que o `dados.txt` descreve. Depois escolha o tipo de falha e, se quiser, emita o laudo.

## Como ler o resultado

- A tela mostra a nota do **relato** e a das **fotos** para cada tipo de falha, e os casos mais parecidos (por similaridade do texto).
- A IA só **pré-seleciona** um tipo quando o relato e as fotos concordam. Se divergirem, nada vem pré-selecionado e o analista escolhe.
- A IA cobre apenas **Bobinagem/Estator** e **Rolamento**.

## Avisos

- A IA é **apenas um apoio**: a decisão final sobre o tipo de falha e a garantia é sempre do analista.
- O **caso 06** mostra uma limitação conhecida: a carcaça quebrada está fora do alcance da IA, que sugere outro tipo. O analista corrige.
- Um resultado **diferente do esperado não é defeito**: os limiares são provisórios e os modelos foram validados de forma limitada, como descrito nos documentos do projeto.
- Ao repetir um caso, o sistema reaproveita a motobomba (mesmo código e OP) e cria uma nova ocorrência.
- Não use dados reais de clientes nos testes.

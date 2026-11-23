# Índice dos exemplos de teste

Cada pasta tem `relato.txt`, `dados.txt`, `etiqueta.png` e as fotos `avaria_N.jpg`. Código, OP, RAT, cliente, etiqueta e relato são fictícios; as fotos de avaria são reais.

| Pasta | Tipo esperado | Código / OP / RAT (fictícios) | O que a IA deve mostrar |
|---|---|---|---|
| `caso_01_estator_queimado` | Bobinagem/Estator | 9998.0001 / 998001 / 99001 | Texto e fotos apontam Bobinagem/Estator, e a IA pré-seleciona Bobinagem/Estator com confiança alta (cerca de 0,99). É o caso mais simples: as duas fontes concordam. |
| `caso_02_estator_enrolamento` | Bobinagem/Estator | 9998.0002 / 998002 / 99002 | Mesmo resultado do caso 01 com outro estator (enrolamento de cobre à mostra): a IA pré-seleciona Bobinagem/Estator (cerca de 0,99). |
| `caso_03_estator_superaquecido` | Bobinagem/Estator | 9998.0003 / 998003 / 99003 | Estator com isolamento derretido: a IA pré-seleciona Bobinagem/Estator (cerca de 1,00). Os casos parecidos têm similaridade baixa (no máximo cerca de 0,36), porque o relato é diferente dos usados no treino; mesmo assim as duas fontes concordam. |
| `caso_04_rolamento_enferrujado` | Rolamento | 9998.0004 / 998004 / 99004 | As fotos pontuam alto para os dois tipos (Bobinagem/Estator 0,87 e Rolamento 0,84), mas o relato aponta Rolamento (nota 1,00 contra 0,40). Só o Rolamento passa nos dois limiares e é pré-selecionado (cerca de 0,92). Mostra texto e foto se completando. |
| `caso_05_selo_e_estator_misto` | Bobinagem/Estator e Rolamento (misto) | 9998.0005 / 998005 / 99005 | As fotos mostram selos e um estator, e o relato fala em rolamento: a IA sugere dois tipos, Bobinagem/Estator (cerca de 0,81) como principal e Rolamento (cerca de 0,71). O analista pode marcar um ou os dois. |
| `caso_06_carcaca_quebrada` | Carcaça | 9998.0006 / 998006 / 99006 | Limitação conhecida: a IA só cobre Bobinagem/Estator e Rolamento, então não reconhece Carcaça. Ela pré-seleciona Bobinagem/Estator (cerca de 0,85) mesmo assim, e o analista deve corrigir para Carcaça. Mostra por que a decisão final é sempre do analista. |

## Relatos fictícios

- **caso_01:** Motobomba parou de funcionar, motor queimado, cheiro de queimado.
- **caso_02:** Motor nao liga, bobina queimada, estator com curto.
- **caso_03:** Bomba parou, motor com sinais de superaquecimento, bobinado danificado.
- **caso_04:** Barulho forte no motor, rolamento travado e eixo com folga.
- **caso_05:** Motor com ruido e vibracao, rolamento com folga.
- **caso_06:** Carcaca do motor quebrada, bomba caiu no transporte.

Os valores (como "cerca de 0,99") vêm do modelo público incluído no repositório e podem variar um pouco entre versões do modelo e das bibliotecas. Um resultado diferente não é defeito.

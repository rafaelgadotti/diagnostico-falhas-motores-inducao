# Inteligência artificial

Como a IA funciona, o que ela mede e onde ela não deve ser usada. Visão geral no [README](../README.md#-como-a-ia-funciona).

## Resultados

**AUC** é uma nota de **0,5 (equivale a um chute) a 1,0 (perfeito)** para a capacidade de separar casos de um tipo dos de outro.

| Modelo | Tipo | AUC |
|---|---|---|
| Foto (CLIP + regressão logística) | Rolamento | **≈ 0,81** (varia de 0,80 a 0,82 em 5 sorteios) |
| Foto (CLIP + regressão logística) | Bobinagem/Estator | **≈ 0,86** (varia de 0,85 a 0,87 em 5 sorteios) |
| Texto (kNN, validação sem circularidade) | Rolamento | ≈ 0,80 |
| Texto (kNN, validação sem circularidade) | Bobinagem/Estator | ≈ 0,69 |

### Limitações

- Os rótulos de referência vieram de **regras de palavras-chave** aplicadas aos relatos e **não foram conferidos à mão por um especialista**. Os valores medem a concordância com essas regras, e **não uma taxa de acerto**.
- Os resultados de Bobinagem/Estator se apoiam em **poucos exemplos negativos**, então têm mais incerteza: **74** atendimentos sem esse tipo na avaliação das fotos (AUC ≈ 0,86) e só **48** na avaliação do texto (AUC ≈ 0,69).
- Os limiares da fusão (0,6 e 0,5) são **provisórios**.
- A IA só conhece **dois tipos de falha**. Em casos de outros tipos, como carcaça, ela pode sugerir algo errado, e por isso a decisão é do analista.
- O modelo foi treinado com dados de uma única empresa, e o desempenho em outros contextos **não foi avaliado**.

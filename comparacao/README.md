# Comparação com o Wix ao vivo

`capturar.py` abre cada página do Wix e a cópia publicada no mesmo Chromium (Playwright), na mesma tela
(desktop 1366 px; celular 390 px com user agent de iPhone), esconde no Wix a faixa de anúncio, desliga
animações nos dois lados, rola a página inteira e salva screenshot, texto visível, links e imagens.
`analisar.py` compara: altura, semelhança do texto (difflib), imagens visíveis e carregadas, e a fração de
pixels que diferem mais de 24 níveis (de 0 a 255). Gera `<modo>/<página>.diff.png` (original | cópia |
mapa da diferença) e `relatorio.json`.

```bash
.venv/bin/python comparacao/capturar.py desktop      # e: celular
.venv/bin/python comparacao/analisar.py
```

## Resultado (2026-12-08, Wix ao vivo × https://neurobucano.github.io)

Ver a tabela de cada rodada na saída do `analisar.py`. O que a comparação encontrou e o que foi corrigido:

| Achado | Causa | Correção |
|---|---|---|
| Programação de 2026 sem negrito e sem quebras de linha | a primeira captura salvou o widget FAQ antes de ele trocar o texto provisório pelo formatado | recaptura com `captura/capturar.py`, que espera o widget |
| Palestrantes de 2026 com outra fonte e outras quebras de linha | fontes do tema ainda não carregadas na primeira captura | idem |
| Home de 2026 no celular 243 px mais alta | o widget calcula margens por JavaScript conforme a largura | versão de celular de 2026 (`2026/m/`) |
| Formulários POWR (2018 inscrições e pôsteres, 2024 pôsteres) trocados por um aviso | o iframe de powr.io não funciona fora do Wix | o conteúdo do iframe virou página local igual, sem envio: o botão mostra "Inscrições encerradas" |

Depois das correções, as 22 páginas (11 no desktop, 11 no celular) têm a mesma altura e o mesmo texto do
original e todas as imagens carregadas. A diferença de pixels fica abaixo de 0,3% em quase todas; os
formulários no celular ficam abaixo de 2% (deslocamento de 2 a 3 px dentro do formulário).

**O que continua diferente, de propósito:** o mapa da home de 2026. O Wix usa o mapa interativo do Google
com a chave de API dele; a cópia usa o mapa incorporado padrão do Google, com o mesmo endereço e o mesmo
pino (cerca de 1% a 2% dos pixels da página). Os mapas de 2018 e 2024 já eram assim e somam menos de
0,1%.

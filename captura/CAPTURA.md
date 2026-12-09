# Como as páginas do Wix foram capturadas (2026-12-07, à noite, horário de Recife)

O Wix não exporta sites: o suporte deles diz que o site "must run on Wix's servers". A cópia foi feita
pelo navegador, salvando o DOM depois que o JavaScript do Wix terminou de montar cada página.

## Páginas

Lidas nos menus e nos sitemaps (`/sitemap.xml` de cada site):

| Edição | Endereço original | Páginas capturadas |
|---|---|---|
| 2018 | https://neurobucano.wixsite.com/neurobucano1 | início, `inscricoes-encerradas`, `copia-inscricoes-encerradas` (pôsteres), e as escondidas do menu `inscricoes` e `posteres` |
| 2024 | https://neurobucano.wixsite.com/neurobucano | início, `palestrantes`, `inscricoes-encerradas`, e a escondida `posteres` |
| 2026 | https://neurobucano.wixsite.com/2026 | início e `blank` (Palestrantes) |

Ficaram de fora as páginas `portfolio` de 2026: são texto de exemplo do template do Wix ("Título do
projeto…"), sem conteúdo do evento.

## 2026, recapturado em 2026-12-08 com `capturar.py`

A comparação com o Wix ao vivo (`../comparacao/`) mostrou que a primeira captura de 2026 saiu cedo demais:
o widget de programação (Wix FAQ) ainda mostrava o texto puro provisório, sem negrito e sem quebras de
linha, e a página de palestrantes ficou com a fonte reserva no lugar da do tema. As duas páginas de 2026
foram recapturadas com `capturar.py` (Playwright), que só salva depois de as fontes carregarem e de o
widget trocar para o texto formatado, nas versões de desktop e de celular (no celular o widget calcula
margens próprias). 2018 e 2024 continuam com a primeira captura, que a comparação confirmou fiel.

## Procedimento da primeira captura (navegador da Addie, Chromium via CDP)

Para cada página, em duas passadas:

1. **Desktop:** janela 1366 × 900. **Celular** (só 2018 e 2024, que no Wix têm um layout móvel separado,
   de 320 px; 2026 é responsivo): user agent de iPhone, 390 × 844, `mobile=True`.
2. Abrir a página, esperar o carregamento, rolar até o fim em passos de 400 a 500 px (o Wix carrega
   imagens e animações de entrada conforme a rolagem) e voltar ao topo.
3. Salvar `'<!DOCTYPE html>\n' + document.documentElement.outerHTML` em `raw/<edição>/<página>.html`
   (celular em `raw/m/<edição>/<página>.html`).
4. Salvar a lista de recursos carregados (`performance.getEntriesByType('resource')`) em `.res.json` e
   uma captura de tela da página inteira em `.orig.png`, para comparar depois. Esses dois ficam só na VPS
   e não entram no Git.

## Depois da captura

`localizar.py` transforma o HTML capturado em páginas autocontidas (ver a docstring dele). A verificação
feita na mesma noite:

- abrir cada cópia com o Wix **bloqueado** no navegador (`*wixstatic.com*`, `*parastorage.com*`,
  `*wix.com*`, `*wixsite.com*`): nenhuma imagem quebrada nas 20 páginas;
- comparar lado a lado a captura de tela do original com a da cópia: mesmo conteúdo e layout, sem a
  faixa de anúncio do Wix (50 px a menos de altura no desktop);
- conferir os 318 links e âncoras das 22 páginas do site: nenhum quebrado.

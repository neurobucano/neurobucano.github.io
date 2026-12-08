#!/usr/bin/env bash
# Refaz o site inteiro em site/ a partir da fonte.
#
#   bash ferramentas/montar.sh [pasta divulgacao do vault lnr-data-course]
#
# 1. as edições 2018, 2024 e 2026, a partir das capturas em captura/raw/ (precisa de internet: os
#    recursos são baixados do CDN do Wix na primeira vez e guardados em captura/cache/);
# 2. a arte e as miniaturas da página do Open Data, a partir do vault lnr-data-course (opcional: sem o
#    argumento, mantém o que já existe em site/opendata/img e site/opendata/material).
#
# As páginas escritas à mão (site/index.html e site/opendata/index.html) não são geradas: são fonte.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q beautifulsoup4 lxml pillow
fi

rm -rf site/2018 site/2024 site/2026 site/assets
.venv/bin/python captura/localizar.py

DIV="${1:-}"
if [ -n "$DIV" ]; then
  FONTE="$DIV/fonte"
  PY="${ARTE_PYTHON:-python3}"   # precisa das dependências de $FONTE/requirements.txt e do Chromium do Playwright
  "$PY" "$FONTE/scripts/arte_site.py" site/opendata/img
  mkdir -p site/opendata/img site/opendata/fonts
  cp "$FONTE/fonts/SpaceGrotesk.ttf" "$FONTE/fonts/IBMPlexMono-Medium.ttf" site/opendata/fonts/
  for f in neurobucano_pata ufpe_sigla_branco ppgeb_branco_DERIVADO cin_horizontal_branco inct_neurocomp_branco_DERIVADO; do
    cp "$FONTE/logos/$f.png" site/opendata/img/
  done
  .venv/bin/python ferramentas/miniaturas.py "$DIV"
fi

# miniaturas das edições na página inicial (precisam de um Chromium; pula se não houver)
CH="${CHROME_BIN:-$(ls -d "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell 2>/dev/null | tail -1)}"
if [ -n "$CH" ] && [ -x "$CH" ]; then
  mkdir -p site/img
  T=$(mktemp -d)
  for e in 2018 2024 2026; do
    "$CH" --headless --disable-gpu --no-sandbox --hide-scrollbars --window-size=1366,854 \
      --virtual-time-budget=6000 --screenshot="$T/ed$e.png" "file://$PWD/site/$e/index.html" 2>/dev/null
    .venv/bin/python -c "from PIL import Image;im=Image.open('$T/ed$e.png').convert('RGB');im.thumbnail((800,800));im.save('site/img/edicao-$e.webp','WEBP',quality=82,method=6)"
  done
  rm -rf "$T"
fi
echo "site/ pronto: $(find site -type f | wc -l) arquivos, $(du -sh site | cut -f1)"

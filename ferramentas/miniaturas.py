#!/usr/bin/env python3
"""Miniaturas leves (WebP, 600 px de largura) das peças de divulgação da página do Open Data.

As peças originais ficam no vault lnr-data-course (outputs/curso-dados-allen/divulgacao/) e são copiadas
para site/opendata/material/ para download. A página mostra só as miniaturas.

Uso: .venv/bin/python ferramentas/miniaturas.py <pasta divulgacao do vault>
"""
import os
import shutil
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(ROOT, "site", "opendata", "material")
PECAS = ["neurobucano-open-data-01-feed.png", "neurobucano-open-data-01-stories.png",
         "neurobucano-open-data-01-banner.png", "neurobucano-open-data-01-a4.pdf"]
MINIS = {  # miniatura -> origem
    "feed.webp": "neurobucano-open-data-01-feed.png",
    "stories.webp": "neurobucano-open-data-01-stories.png",
    "banner.webp": "neurobucano-open-data-01-banner.png",
    "a4.webp": "neurobucano-open-data-01-a4.png",
}


def main(div):
    os.makedirs(os.path.join(MAT, "miniaturas"), exist_ok=True)
    for p in PECAS:
        shutil.copy2(os.path.join(div, p), os.path.join(MAT, p))
    for mini, orig in MINIS.items():
        im = Image.open(os.path.join(div, orig)).convert("RGB")
        im.thumbnail((600, 10000), Image.LANCZOS)
        out = os.path.join(MAT, "miniaturas", mini)
        im.save(out, "WEBP", quality=82, method=6)
        print(out, im.size, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])

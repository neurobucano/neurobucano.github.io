#!/usr/bin/env python3
"""Compara as capturas de capturar.py: texto visível, links, imagens e pixels.

Métricas por página:
- texto: semelhança das linhas de innerText (difflib, 0 a 1) e as linhas que só existem de um lado;
- links: rótulos dos links visíveis que só existem de um lado;
- imagens: quantas visíveis, quantas carregadas;
- pixels: % de pixels que diferem mais de 24 níveis (em 0-255, média dos canais), na área comum;
  e o mesmo por faixas de 300 px, para achar onde está a diferença.
Gera comparacao/<modo>/<chave>.diff.png (original | cópia | mapa de diferença) e comparacao/relatorio.json.

Uso: .venv/bin/python comparacao/analisar.py
"""
import difflib
import json
import os
import re

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
LIMIAR = 24


def linhas(t):
    out = []
    for l in t.split("\n"):
        l = re.sub(r"\s+", " ", l.replace("\u200b", "")).strip()
        if l:
            out.append(l)
    return out


def comparar_pixels(pa, pb, saida):
    a = Image.open(pa).convert("RGB"); b = Image.open(pb).convert("RGB")
    w = min(a.width, b.width); h = min(a.height, b.height)
    A = np.asarray(a.crop((0, 0, w, h)), dtype=np.int16); Bm = np.asarray(b.crop((0, 0, w, h)), dtype=np.int16)
    d = np.abs(A - Bm).mean(axis=2)
    m = d > LIMIAR
    faixas = []
    for y in range(0, h, 300):
        f = m[y:y + 300].mean() * 100
        if f > 2:
            faixas.append((y, round(f, 1)))
    heat = np.zeros((h, w, 3), dtype=np.uint8); heat[..., 0] = np.clip(d * 3, 0, 255).astype(np.uint8)
    base = (np.asarray(a.crop((0, 0, w, h))).astype(np.uint16) // 3).astype(np.uint8)
    heat = np.maximum(heat, base)
    esc = 0.5 if w > 800 else 1
    tiles = [a, b, Image.fromarray(heat)]
    tiles = [t.resize((int(t.width * esc), int(t.height * esc))) for t in tiles]
    H = max(t.height for t in tiles)
    out = Image.new("RGB", (sum(t.width for t in tiles) + 20, min(H, 12000)), "white")
    x = 0
    for t in tiles:
        out.paste(t, (x, 0)); x += t.width + 10
    out.save(saida)
    return round(m.mean() * 100, 2), faixas, (a.height, b.height)


def main():
    rel = {}
    for modo in ("desktop", "celular"):
        base = os.path.join(ROOT, modo)
        if not os.path.isdir(base):
            continue
        for ed in sorted(os.listdir(base)):
            for f in sorted(os.listdir(os.path.join(base, ed))):
                if not f.endswith(".wix.json"):
                    continue
                k = f"{ed}/{f[:-9]}"; p = os.path.join(base, k)
                if not os.path.exists(p + ".copia.json"):
                    continue
                w = json.load(open(p + ".wix.json")); c = json.load(open(p + ".copia.json"))
                lw, lc = linhas(w["text"]), linhas(c["text"])
                sm = difflib.SequenceMatcher(None, lw, lc)
                so_wix = [l for l in lw if l not in lc]; so_copia = [l for l in lc if l not in lw]
                links_w = [x for x in w["links"] if x]; links_c = [x for x in c["links"] if x]
                px, faixas, alturas = comparar_pixels(p + ".wix.png", p + ".copia.png", p + ".diff.png")
                rel[f"{modo}:{k}"] = dict(
                    altura=alturas, texto=round(sm.ratio(), 4), linhas=(len(lw), len(lc)),
                    so_wix=so_wix[:12], so_copia=so_copia[:12],
                    links_so_wix=sorted(set(links_w) - set(links_c)), links_so_copia=sorted(set(links_c) - set(links_w)),
                    imgs=(len(w["imgs"]), sum(i["ok"] for i in w["imgs"]), len(c["imgs"]), sum(i["ok"] for i in c["imgs"])),
                    pixels_diferentes=px, faixas=faixas[:10])
                r = rel[f"{modo}:{k}"]
                print(f"{modo:8} {k:34} alt {alturas[0]:>6}/{alturas[1]:<6} texto {r['texto']:.3f}  "
                      f"img {r['imgs'][1]}/{r['imgs'][0]} vs {r['imgs'][3]}/{r['imgs'][2]}  pixels≠ {px:5.2f}%")
    json.dump(rel, open(os.path.join(ROOT, "relatorio.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Captura o DOM renderizado de páginas do Wix, esperando o site terminar de montar.

Feito em 2026-12-08 para refazer as páginas de 2026 (Wix Harmony): a primeira captura, pelo navegador da
Addie, salvou o widget de programação (Wix FAQ) antes de ele trocar o texto puro provisório pelo texto
formatado (Ricos), e antes de as fontes do tema serem injetadas. Aqui a página só é salva depois de:
carregamento, rolagem até o fim, as fontes do documento carregadas (`document.fonts.ready`) e, se a página
tiver o widget FAQ, as respostas já em Ricos.

Uso: .venv/bin/python captura/capturar.py [--celular] [chave ...]   (padrão: as páginas de 2026)
Saída: captura/raw/<chave>.html (celular: captura/raw/m/<chave>.html) e .res.json (não versionado)

O widget de programação de 2026 calcula margens por JavaScript conforme a largura da tela: por isso 2026
também tem versão de celular, embora o tema seja responsivo.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
W = "https://neurobucano.wixsite.com"
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/17.5 Mobile/15E148 Safari/604.1")
PAGINAS = {
    "2026/index": f"{W}/2026",
    "2026/blank": f"{W}/2026/blank",
}


def capturar(page, url, out):
    page.goto(url, wait_until="load", timeout=120000)
    page.wait_for_timeout(4000)
    h, y = page.evaluate("document.documentElement.scrollHeight"), 0
    while y < h:
        page.evaluate(f"window.scrollTo(0,{y})"); page.wait_for_timeout(400); y += 400
        h = page.evaluate("document.documentElement.scrollHeight")
    page.wait_for_timeout(3000)
    page.evaluate("document.fonts.ready.then(()=>1)")
    if page.query_selector("[data-hook^=list-item-answer]"):
        page.wait_for_function("[...document.querySelectorAll('[data-hook^=list-item-answer]')]"
                               ".every(e=>e.querySelector('[data-hook=rcv-block-first], .RGugU, [class*=ricos]'))",
                               timeout=30000)
    page.wait_for_timeout(2000)
    page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(1500)
    html = page.evaluate("'<!DOCTYPE html>\\n'+document.documentElement.outerHTML")
    res = page.evaluate("performance.getEntriesByType('resource').map(r=>r.name)")
    fontes = page.evaluate("[...document.fonts].filter(f=>f.status=='loaded').map(f=>f.family)")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out + ".html", "w", encoding="utf-8").write(html)
    json.dump(res, open(out + ".res.json", "w"))
    return len(html), sorted(set(fontes))


def main():
    celular = "--celular" in sys.argv
    chaves = [a for a in sys.argv[1:] if a != "--celular"] or list(PAGINAS)
    exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe if os.path.exists(exe) else None, args=["--no-sandbox"])
        if celular:
            ctx = b.new_context(viewport={"width": 390, "height": 844}, screen={"width": 390, "height": 844},
                                is_mobile=True, has_touch=True, user_agent=IPHONE)
        else:
            ctx = b.new_context(viewport={"width": 1366, "height": 900}, screen={"width": 1366, "height": 900})
        for k in chaves:
            page = ctx.new_page()
            destino = os.path.join(ROOT, "raw", "m", k) if celular else os.path.join(ROOT, "raw", k)
            n, fontes = capturar(page, PAGINAS[k], destino)
            print(f"{k}: {n // 1024} KB; fontes carregadas: {', '.join(fontes)}")
            page.close()
        b.close()


if __name__ == "__main__":
    main()

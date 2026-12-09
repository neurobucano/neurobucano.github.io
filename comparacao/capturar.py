#!/usr/bin/env python3
"""Captura cada página do Wix ao vivo e a cópia publicada, nas mesmas condições, para comparar.

Para cada par (desktop 1366 px; celular 390 px com user agent de iPhone): screenshot da página inteira,
texto visível (innerText), rótulos dos links visíveis e imagens visíveis (tamanho e se carregou).
No Wix, antes de capturar, esconde a faixa de anúncio e o selo do Harmony, como a cópia faz, e desliga
animações nos dois lados.

Uso: .venv/bin/python comparacao/capturar.py [desktop|celular] [chave ...]
Saída: comparacao/<modo>/<chave>.{wix,copia}.{png,json}
"""
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
COPIA = os.environ.get("COPIA", "https://neurobucano.github.io/")
CSS = ("#WIX_ADS,.WIX_ADS{display:none!important}:root,body{--wix-ads-height:0px!important;"
       "--wix-ads-top-height:0px!important}a[href*='wixharmony.com']{display:none!important}"
       "*,*::before,*::after{animation:none!important;transition:none!important}")
EXTRACT = """() => {const vis=e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);
 return r.width>0&&r.height>0&&cs.visibility!='hidden'&&cs.display!='none'&&cs.opacity!='0'};
 return {text:document.body.innerText,
  links:[...document.querySelectorAll('a[href]')].filter(vis).map(a=>(a.innerText||a.getAttribute('aria-label')||'').trim().slice(0,60)),
  imgs:[...document.querySelectorAll('img')].filter(vis).map(i=>{const r=i.getBoundingClientRect();
    return {x:Math.round(r.left),y:Math.round(r.top+scrollY),w:Math.round(r.width),h:Math.round(r.height),ok:i.complete&&i.naturalWidth>0}}),
  h:document.documentElement.scrollHeight, title:document.title}}"""
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/17.5 Mobile/15E148 Safari/604.1")


def capturar(page, url, out):
    page.goto(url, wait_until="load", timeout=90000)
    page.wait_for_timeout(3000)
    page.add_style_tag(content=CSS)
    h, y = page.evaluate("document.documentElement.scrollHeight"), 0
    while y < h:
        page.evaluate(f"window.scrollTo(0,{y})"); page.wait_for_timeout(350); y += 450
        h = page.evaluate("document.documentElement.scrollHeight")
    page.wait_for_timeout(1500); page.evaluate("window.scrollTo(0,0)"); page.wait_for_timeout(1500)
    d = page.evaluate(EXTRACT)
    d["url_final"] = page.url
    page.screenshot(path=out + ".png", full_page=True, timeout=120000)
    json.dump(d, open(out + ".json", "w"), ensure_ascii=False)
    return d["h"]


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "desktop"
    pares = json.load(open(os.path.join(ROOT, "pares.json")))
    if len(sys.argv) > 2:
        pares = {k: pares[k] for k in sys.argv[2:]}
    exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe if os.path.exists(exe) else None, args=["--no-sandbox"])
        if modo == "celular":
            ctx = b.new_context(viewport={"width": 390, "height": 844}, screen={"width": 390, "height": 844},
                                device_scale_factor=1, is_mobile=True, has_touch=True, user_agent=IPHONE)
        else:
            ctx = b.new_context(viewport={"width": 1366, "height": 900}, screen={"width": 1366, "height": 900},
                                device_scale_factor=1)
        for k, u in pares.items():
            out = os.path.join(ROOT, modo, k)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            t = time.time()
            try:
                page = ctx.new_page()
                h1 = capturar(page, u, out + ".wix")
                h2 = capturar(page, COPIA + k + ".html", out + ".copia")
                print(f"{k}: wix {h1}px, cópia {h2}px ({time.time()-t:.0f}s)", flush=True)
                page.close()
            except Exception as e:  # noqa: BLE001
                print(f"{k}: ERRO {str(e)[:160]}", flush=True)
        b.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Converte as páginas do Wix capturadas (DOM renderizado) em páginas estáticas autocontidas.

Entrada: captura/raw/<edicao>/<pagina>.html (outerHTML depois da renderização e da rolagem, feito por
captura/capturar.py no navegador). Saída: site/<edicao>/<pagina>.html e site/assets/.

O que faz em cada página:
- tira todo o JavaScript do Wix (script, noscript, preload/modulepreload) e as metas que apontam pro Wix;
- baixa imagens, vídeos, fontes e CSS para site/assets/ e reescreve as referências como caminhos relativos;
- reescreve os links internos entre páginas do mesmo site para caminhos relativos;
- troca os mapas (Wix Google Maps) por um embed simples do Google Maps com o endereço da página;
- troca os formulários POWR (que só funcionavam dentro do Wix) por um aviso de formulário encerrado;
- esconde a faixa de anúncio do plano gratuito do Wix;
- em 2026, dá ids às seções Programação e Inscrições, que no Wix eram âncoras via JavaScript.

Uso: .venv/bin/python captura/localizar.py   (a partir da raiz neurobucano-site/)
"""
import concurrent.futures as cf
import hashlib
import json
import mimetypes
import os
import re
import sys
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup, Comment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "captura", "raw")
OUT = os.path.join(ROOT, "site")
ASSETS = os.path.join(OUT, "assets")
CACHE = os.path.join(ROOT, "captura", "cache")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"

W = "https://neurobucano.wixsite.com"
# página capturada -> URL original
PAGES = {
    "2018/index": f"{W}/neurobucano1",
    "2018/inscricoes-encerradas": f"{W}/neurobucano1/inscricoes-encerradas",
    "2018/copia-inscricoes-encerradas": f"{W}/neurobucano1/copia-inscricoes-encerradas",
    "2018/inscricoes": f"{W}/neurobucano1/inscricoes",
    "2018/posteres": f"{W}/neurobucano1/posteres",
    "2024/index": f"{W}/neurobucano",
    "2024/palestrantes": f"{W}/neurobucano/palestrantes",
    "2024/inscricoes-encerradas": f"{W}/neurobucano/inscricoes-encerradas",
    "2024/posteres": f"{W}/neurobucano/posteres",
    "2026/index": f"{W}/2026",
    "2026/blank": f"{W}/2026/blank",
}
# Versões de celular. O Wix clássico (2018, 2024) serve um layout móvel separado, de 320 px. 2026 é
# responsivo, mas o widget de programação calcula margens por JavaScript conforme a largura: capturado à
# parte no celular (captura/capturar.py --celular).
for _k in [k for k in PAGES if k.split("/")[0] in ("2018", "2024", "2026")]:
    _e, _p = _k.split("/")
    PAGES[f"{_e}/m/{_p}"] = PAGES[_k]
MOBILE_PAGES = {k for k in PAGES if "/m/" in k}

# URL (sem barra final) -> página local. Os dois links da home de 2018 apontam para /neurobucano/...,
# endereço antigo do site de 2018 antes da cópia para /neurobucano1; levam às páginas de 2018.
LINKS = {u.rstrip("/"): k for k, u in PAGES.items() if "/m/" not in k}
LINKS[f"{W}/neurobucano/inscricoes"] = "2018/inscricoes"
LINKS_2018_EXTRA = {f"{W}/neurobucano/posteres": "2018/posteres"}

# Mapas, em ordem de aparição na página. Endereços copiados do texto da própria página.
MAPS = {
    "2018/index": ["Centro de Ciências Exatas e da Natureza, UFPE, Av. Prof. Moraes Rego, 1235, Cidade Universitária, Recife - PE, 50670-901"],
    "2024/index": [
        "Departamento de Física, UFPE, Av. Prof. Moraes Rego, 1235, Cidade Universitária, Recife - PE, 50670-901",
        "Real Hospital Português, Av. Agamenon Magalhães, 4760, Paissandu, Recife - PE, 52010-075",
    ],
    "2026/index": ["Av. Marquês de Olinda, 200, Bairro do Recife, Recife - PE, 50030-000"],
}

AVISO_FORM = (
    '<div style="width:100%;height:100%;min-height:160px;display:flex;align-items:center;'
    'justify-content:center;box-sizing:border-box;padding:24px;border:1px dashed #9a9a9a;'
    'background:#fafafa;color:#444;font:16px/1.5 Helvetica,Arial,sans-serif;text-align:center">'
    "Inscrições encerradas.<br>O formulário desta página funcionava dentro do Wix e não foi preservado "
    "nesta cópia de arquivo.</div>"
)
CSS_EXTRA = """
#WIX_ADS, .WIX_ADS { display: none !important; }
:root, body { --wix-ads-height: 0px !important; --wix-ads-top-height: 0px !important; }
a[href*="wixharmony.com"], a[href*="wix.com/lp"], a[href*="wix.com/lpviral"] { display: none !important; }
#programacao, #inscricoes { scroll-margin-top: 96px; }
"""

session_downloads = {}

# Os formulários POWR puxam CSS de fontes do Wix com milhares de @font-face (2,5 MB, ~13 mil arquivos de
# fonte). Ao processar essas páginas, só ficam as famílias que o formulário usa de fato (medido no
# navegador em 2026-12-08: fontes carregadas e font-family calculado dos elementos com texto).
FONTES_POWR = {"gordita", "gordita bold", "helvetica-w01-light", "helvetica-w01-bold", "open sans", "roboto"}
FILTRO_FONTES = None


def filtra_font_face(text):
    if not FILTRO_FONTES or text.count("@font-face") < 40:
        return text
    def manter(m):
        fam = re.search(r"font-family\s*:\s*([^;}]+)", m.group(0), re.I)
        nome = fam.group(1).strip().strip("'\"").lower() if fam else ""
        return m.group(0) if nome in FILTRO_FONTES else ""
    return re.sub(r"@font-face\s*\{[^}]*\}", manter, text)


def fname_for(url, ctype=None):
    h = hashlib.sha1(url.encode()).hexdigest()[:12]
    path = urllib.parse.urlparse(url).path
    base = os.path.basename(path)
    ext = os.path.splitext(base)[1].lower()
    if not re.fullmatch(r"\.[a-z0-9]{2,5}", ext or ""):
        ext = mimetypes.guess_extension((ctype or "").split(";")[0].strip()) or ".bin"
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.splitext(base)[0])[:40].strip("-") or "a"
    return f"{stem}-{h}{ext}"


def fetch(url):
    """Baixa url para o cache (uma vez). Devolve (bytes, content-type) ou (None, None)."""
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.sha1(url.encode()).hexdigest()
    p = os.path.join(CACHE, key)
    if os.path.exists(p):
        meta = json.load(open(p + ".json"))
        return open(p, "rb").read(), meta.get("ctype")
    try:
        safe_url = urllib.parse.quote(url, safe=":/?&=%#,~@!$'()*+;[]")
        req = urllib.request.Request(safe_url, headers={"User-Agent": UA, "Referer": W + "/"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data, ctype = r.read(), r.headers.get("Content-Type", "")
    except Exception as e:  # noqa: BLE001
        print(f"  FALHOU {url[:110]} ({e})", file=sys.stderr)
        return None, None
    open(p, "wb").write(data)
    json.dump({"url": url, "ctype": ctype}, open(p + ".json", "w"))
    return data, ctype


def norm(u, base=None):
    u = u.strip().replace("&amp;", "&")
    if u.startswith("//"):
        u = "https:" + u
    if base and not re.match(r"^(https?:|data:|#)", u):
        u = urllib.parse.urljoin(base, u)
    return u


def is_asset(u):
    return u.startswith("http") and not u.startswith(W)


def localize(url, css_depth=0):
    """Garante o arquivo em assets/ e devolve o nome. CSS é processado recursivamente."""
    if url in session_downloads:
        return session_downloads[url]
    data, ctype = fetch(url)
    if data is None:
        session_downloads[url] = None
        return None
    name = fname_for(url, ctype)
    if name.endswith(".css") or "text/css" in (ctype or ""):
        if not name.endswith(".css"):
            name += ".css"
        text = filtra_font_face(data.decode("utf-8", "replace"))
        text = rewrite_css(text, base=url, prefix="", depth=css_depth + 1)
        data = text.encode()
    os.makedirs(ASSETS, exist_ok=True)
    open(os.path.join(ASSETS, name), "wb").write(data)
    session_downloads[url] = name
    return name


CSS_URL = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)")
CSS_IMPORT = re.compile(r"@import\s+(['\"])([^'\"]+)\1")


def rewrite_css(text, base, prefix, depth=0):
    def rep(m):
        raw = m.group(2)
        if raw.startswith("data:") or raw.startswith("#"):
            return m.group(0)
        u = norm(re.sub(r"\\(.)", r"\1", raw), base)   # escapes de CSS: url(open\ sans.woff2)
        if not u.startswith("http") or depth > 3:
            return m.group(0)
        n = localize(u, depth)
        return f'url("{prefix}{n}")' if n else m.group(0)

    text = CSS_URL.sub(rep, text)
    text = CSS_IMPORT.sub(lambda m: f'@import "{prefix}{localize(norm(m.group(2), base), depth) or m.group(2)}"', text)
    return text


def prefetch(urls):
    with cf.ThreadPoolExecutor(16) as ex:
        list(ex.map(fetch, sorted(urls)))


def split_srcset(v):
    parts = re.split(r",\s+(?=(?:https?:)?//|/)", v.strip())
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        bits = p.rsplit(" ", 1)
        if len(bits) == 2 and re.fullmatch(r"[\d.]+[wx]", bits[1]):
            out.append((bits[0], bits[1]))
        else:
            out.append((p, ""))
    return out


def rel_page(src_key, dst_key, anchor=""):
    src_dir = os.path.dirname(src_key)
    dst = dst_key + ".html"
    r = os.path.relpath(dst, src_dir) if src_dir else dst
    return r + (("#" + anchor) if anchor else "")


_ANCHORS = {}


def anchors_for(edition):
    """data-anchor do Wix -> id do elemento-alvo, lido do menu de âncoras de todas as páginas da edição."""
    if edition not in _ANCHORS:
        m = {}
        for k in PAGES:
            if k.startswith(edition + "/"):
                raw = open(raw_path(k), encoding="utf-8").read()
                for a, c in re.findall(r'data-anchor="([^"]+)" data-anchor-comp-id="([^"]+)"', raw):
                    m[a] = c
        _ANCHORS[edition] = m
    return _ANCHORS[edition]


# Formulários POWR capturados por capturar.py --powr: viram páginas locais <edição>/powr-<página>.html,
# iguais na aparência e sem envio. O iframe da página (desktop e celular) passa a apontar para elas.
POWR_BASE = "https://www.powr.io/plugins/form-builder/"
POWR_PAGES = {"2018/powr-inscricoes": "2018/inscricoes", "2018/powr-posteres": "2018/posteres",
              "2024/powr-posteres": "2024/posteres"}
for _k in POWR_PAGES:
    PAGES[_k] = POWR_BASE
POWR_JS = """document.addEventListener('submit',function(e){e.preventDefault();e.stopPropagation();
alert('Inscrições encerradas. Esta é uma cópia de arquivo do formulário, que não envia dados.');},true);
document.addEventListener('click',function(e){var b=e.target.closest('button,[type=submit],[role=button]');
if(b&&/inscri|enviar|submit|confirm/i.test(b.textContent||b.value||'')){e.preventDefault();e.stopPropagation();
alert('Inscrições encerradas. Esta é uma cópia de arquivo do formulário, que não envia dados.');}},true);"""


def raw_path(key):
    if key in POWR_PAGES:
        return os.path.join(RAW, "powr", POWR_PAGES[key] + ".html")
    if key in MOBILE_PAGES:
        e, _, p = key.split("/")
        return os.path.join(RAW, "m", e, p + ".html")
    return os.path.join(RAW, key + ".html")


def to_mobile(key, dst):
    """Numa página móvel, links para páginas de desktop da mesma edição vão para a gêmea móvel."""
    if key in MOBILE_PAGES:
        e, p = dst.split("/", 1)
        m = f"{e}/m/{p}"
        if m in MOBILE_PAGES:
            return m
    return dst


# Menu ☰ das páginas móveis: o Wix desenha o menu por JavaScript; aqui ele abre a lista de links que o
# próprio Wix deixa escondida no HTML (ul dentro de #TINY_MENU).
MENU_CSS = """
#TINY_MENU ul.aberto { display: block !important; position: fixed; top: 52px; right: 10px; z-index: 99999;
  margin: 0; padding: 6px 0; list-style: none; min-width: 210px; background: #fff; border-radius: 6px;
  box-shadow: 0 6px 24px rgba(0,0,0,.22); }
#TINY_MENU ul.aberto a { display: block; padding: 13px 22px; color: #222; text-decoration: none;
  font: 17px/1.2 Helvetica, Arial, sans-serif; }
"""
MENU_JS = """document.addEventListener('click',function(e){var u=document.querySelector('#TINY_MENU ul');if(!u)return;
if(e.target.closest('[data-testid=tinymenu-menubutton]')){u.classList.toggle('aberto');u.setAttribute('aria-hidden',!u.classList.contains('aberto'));
u.querySelectorAll('a').forEach(function(a){a.removeAttribute('tabindex')});}else if(!e.target.closest('#TINY_MENU ul')||e.target.closest('a')){u.classList.remove('aberto');}});"""

# Menu ☰ de 2026 (Wix Harmony): o painel só existe depois do clique, criado por JavaScript. Aqui ele é
# montado com os mesmos links da barra de navegação de desktop.
MENU26_CSS = """
#menu-movel { position: fixed; top: 64px; right: 12px; z-index: 99999; display: none; min-width: 220px;
  padding: 6px 0; background: #fffdf5; border-radius: 8px; box-shadow: 0 6px 24px rgba(0,0,0,.22); }
#menu-movel.aberto { display: block; }
#menu-movel a { display: block; padding: 14px 22px; color: #111; text-decoration: none; font-size: 17px; }
"""
MENU26_JS = """document.addEventListener('click',function(e){var m=document.getElementById('menu-movel');
if(!m){m=document.createElement('div');m.id='menu-movel';var nav=document.querySelector('nav.navbar');
if(nav)nav.querySelectorAll('a').forEach(function(a){var c=document.createElement('a');c.href=a.getAttribute('href');c.textContent=a.textContent.trim();m.appendChild(c)});
document.body.appendChild(m);}
if(e.target.closest('.hamburger-open-button')){m.classList.toggle('aberto');}
else if(!e.target.closest('#menu-movel')||e.target.closest('a')){m.classList.remove('aberto');}});"""

REDIRECT = {
    # desktop -> celular, e celular -> desktop, pela largura da tela; preserva a âncora
    "desktop": "if(screen.width<760){location.replace('m/%s.html'+location.hash)}",
    "mobile": "if(screen.width>=760){location.replace('../%s.html'+location.hash)}",
}


def process(key):
    global FILTRO_FONTES
    FILTRO_FONTES = FONTES_POWR if key in POWR_PAGES else None
    url = PAGES[key]
    base = POWR_BASE if key in POWR_PAGES else url
    raw = open(raw_path(key), encoding="utf-8").read()
    soup = BeautifulSoup(raw, "lxml")
    prefix = "../" * key.count("/") + "assets/"

    for t in soup.find_all(["script", "noscript"]):
        t.decompose()
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for l in soup.find_all("link"):
        rel = " ".join(l.get("rel") or []).lower()
        if not any(x in rel for x in ("stylesheet", "icon")):
            l.decompose()
    for m in soup.find_all("meta"):
        if (m.get("name") or "").lower() in ("generator",) or (m.get("http-equiv") or "").lower() == "x-wix-meta-site-id":
            m.decompose()
    # metadados do Wix que só carregam URLs para o JavaScript deles
    for tag in soup.find_all(True):
        for attr in ("data-image-info", "data-href", "data-url", "data-bg-effect-name", "data-src"):
            if attr in tag.attrs and attr != "data-src":
                del tag[attr]
    ads = soup.find(id="WIX_ADS")
    if ads:
        ads.decompose()

    # o Wix móvel transforma sequências de números em links de telefone (até CEP e "(1999-2002)"): desfaz
    for a in soup.find_all("a", href=re.compile(r"^tel:")):
        a.unwrap()
    fd = soup.new_tag("meta", attrs={"name": "format-detection", "content": "telephone=no"})
    soup.head.append(fd)

    # formulários POWR
    for f in soup.find_all("iframe"):
        if "powr.io" in (f.get("src") or ""):
            ed, pg = key.replace("/m/", "/").split("/")
            local = f"{ed}/powr-{pg}"
            if local in POWR_PAGES and os.path.exists(raw_path(local)):
                f["src"] = ("../" if "/m/" in key else "") + f"powr-{pg}.html"
            else:
                f.replace_with(BeautifulSoup(AVISO_FORM, "lxml").div)
    if key in POWR_PAGES:
        for m in soup.find_all("meta", attrs={"property": re.compile("^og:")}):
            m.decompose()
        bj = soup.new_tag("script"); bj.string = POWR_JS; soup.head.append(bj)
        # o reCAPTCHA invisível do formulário não tem função numa cópia que não envia
        for f in soup.find_all("iframe"):
            if "recaptcha" in (f.get("src") or "") or "recaptcha" in (f.get("title") or "").lower():
                f.decompose()
        for d in soup.select(".grecaptcha-badge, [class*=grecaptcha]"):
            d.decompose()
    # mapas
    maps = list(MAPS.get(key.replace("/m/", "/"), []))
    map_slots = []
    for f in soup.find_all("iframe"):
        if (f.get("title") or "") == "Google Maps" or "googleMap" in (f.get("src") or ""):
            map_slots.append(f)
    for c in soup.select('[class*="_mapContainer_"]'):
        map_slots.append(c)
    for slot, addr in zip(map_slots, maps):
        q = urllib.parse.quote(addr)
        iframe = soup.new_tag(
            "iframe",
            src=f"https://maps.google.com/maps?q={q}&hl=pt-BR&z=16&output=embed",
            title=f"Mapa: {addr}",
            loading="lazy",
            style="border:0;width:100%;height:100%;min-height:250px;display:block",
            referrerpolicy="no-referrer-when-downgrade",
        )
        if slot.name == "iframe":
            slot.replace_with(iframe)
        else:
            slot.clear()
            slot.append(iframe)
    if len(map_slots) != len(maps):
        print(f"  AVISO {key}: {len(map_slots)} mapas na página, {len(maps)} endereços", file=sys.stderr)

    # âncoras de 2026
    if key in ("2026/index", "2026/m/index"):
        for sec in soup.find_all("section"):
            txt = sec.get_text(" ", strip=True)
            for anchor, word in (("programacao", "Programação"), ("inscricoes", "Inscrições")):
                hs = [h for h in sec.find_all(re.compile("^h[1-6]$")) if h.get_text(strip=True) == word]
                if hs and not soup.find(id=anchor):
                    hs[0]["id"] = anchor

    # coleta de recursos para baixar em paralelo
    want = set()
    for tag in soup.find_all(True):
        for attr in ("src", "poster", "data-src"):
            v = tag.get(attr)
            if v and tag.name != "iframe" and is_asset(norm(v, base)):
                want.add(norm(v, base))
        if tag.get("srcset"):
            for u, _ in split_srcset(tag["srcset"]):
                if is_asset(norm(u, base)):
                    want.add(norm(u, base))
        if tag.name == "link" and tag.get("href") and is_asset(norm(tag["href"], base)):
            want.add(norm(tag["href"], base))
        for attr in ("href", "xlink:href"):
            if tag.name in ("image", "use") and tag.get(attr) and is_asset(norm(tag[attr], base)):
                want.add(norm(tag[attr], base))
    prefetch(want)

    # reescrita
    for tag in soup.find_all(True):
        for attr in ("src", "poster", "data-src"):
            v = tag.get(attr)
            if v and tag.name != "iframe" and is_asset(norm(v, base)):
                n = localize(norm(v, base))
                if n:
                    tag[attr] = prefix + n
        if tag.get("srcset"):
            cands = []
            for u, d in split_srcset(tag["srcset"]):
                n = localize(norm(u, base)) if is_asset(norm(u, base)) else None
                cands.append(((prefix + n) if n else u) + ((" " + d) if d else ""))
            tag["srcset"] = ", ".join(cands)
        if tag.name == "link" and tag.get("href") and is_asset(norm(tag["href"], base)):
            n = localize(norm(tag["href"], base))
            if n:
                tag["href"] = prefix + n
        for attr in ("href", "xlink:href"):
            if tag.name in ("image", "use") and tag.get(attr) and is_asset(norm(tag[attr], base)):
                n = localize(norm(tag[attr], base))
                if n:
                    tag[attr] = prefix + n
        st = tag.get("style")
        if st and "url(" in st:
            tag["style"] = rewrite_css(st, base=url, prefix=prefix)
        # links entre páginas
        if tag.name == "a" and tag.get("href", "").startswith(W):
            h = tag["href"]
            base, _, anchor = h.partition("#")
            base = base.rstrip("/").split("?")[0]
            if not anchor and tag.get("data-anchor"):
                anchor = anchors_for(key.split("/")[0]).get(tag["data-anchor"], "")
            dst = LINKS.get(base) or (LINKS_2018_EXTRA.get(base) if key.startswith("2018/") else None)
            if dst:
                dst = to_mobile(key, dst)
                if dst == key and anchor:
                    tag["href"] = "#" + anchor
                else:
                    tag["href"] = rel_page(key, dst, anchor)
            else:
                print(f"  link sem destino local em {key}: {h}", file=sys.stderr)
        if tag.name == "a" and tag.get("data-anchor") == "SCROLL_TO_TOP":
            tag["href"] = "#"
        if tag.name == "a" and "data-anchor" in tag.attrs:
            del tag["data-anchor"]
    for st in soup.find_all("style"):
        if st.string and "sourceMappingURL" in st.string:
            st.string = re.sub(r"/\*#\s*sourceMappingURL=[^*]*\*/", "", st.string)
        if st.string and "url(" in st.string:
            st.string = rewrite_css(st.string, base=url, prefix=prefix)

    head = soup.head
    extra = soup.new_tag("style", id="arquivo-estatico")
    extra.string = CSS_EXTRA
    head.append(extra)
    page = key.split("/")[-1]
    if key in MOBILE_PAGES:
        sc = soup.new_tag("script"); sc.string = REDIRECT["mobile"] % page; head.insert(0, sc)
    elif key.replace("/", "/m/", 1) in MOBILE_PAGES:
        sc = soup.new_tag("script"); sc.string = REDIRECT["desktop"] % page; head.insert(0, sc)
    # menu ☰: 2026 é Wix Harmony (painel montado por JS); 2018 e 2024 têm o TINY_MENU clássico
    if key.startswith("2026/"):
        mc = soup.new_tag("style"); mc.string = MENU26_CSS; head.append(mc)
        mj = soup.new_tag("script"); mj.string = MENU26_JS; head.append(mj)
    elif key in MOBILE_PAGES:
        mc = soup.new_tag("style"); mc.string = MENU_CSS; head.append(mc)
        mj = soup.new_tag("script"); mj.string = MENU_JS; head.append(mj)
    data = "2026-12-08" if key.startswith("2026/") else "2026-12-07"
    head.insert(0, Comment(f" Copia estatica de {url}, capturada do Wix em {data}, horario de Recife "))

    out = os.path.join(OUT, key + ".html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    html = str(soup)
    if not html.lstrip().lower().startswith("<!doctype"):
        html = "<!DOCTYPE html>\n" + html
    open(out, "w", encoding="utf-8").write(html)
    left = sorted(set(re.findall(r"https?://(?:static\.wixstatic|static\.parastorage|video\.wixstatic)[^\s\"')]+", html)))
    print(f"{key}: {len(html)//1024} KB, {len(want)} recursos, {len(left)} URLs do Wix restantes")
    for u in left[:5]:
        print("   resta:", u[:140])


if __name__ == "__main__":
    keys = sys.argv[1:] or list(PAGES)
    for k in keys:
        process(k)
    total = sum(os.path.getsize(os.path.join(ASSETS, f)) for f in os.listdir(ASSETS))
    print(f"assets: {len(os.listdir(ASSETS))} arquivos, {total/1e6:.1f} MB")

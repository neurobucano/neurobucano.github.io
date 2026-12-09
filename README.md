# Site do Neurobucano

Site estático do Neurobucano, Seminário de Neurociências em Pernambuco: uma página inicial, as cópias de
arquivo dos sites das três edições (que viviam no Wix) e a página do **Neurobucano Open Data, Edição 01**.

Montado pela Addie na noite de 7 para 8/12/2026, a pedido do Johseph. Nada aqui depende do Wix: todo recurso (imagem,
fonte, CSS) está em `site/`.

## O que tem em `site/`

| Caminho | O que é |
|---|---|
| `index.html` | Página inicial: o Open Data em destaque e as três edições. Escrita à mão |
| `opendata/` | Página do Neurobucano Open Data, Edição 01. Escrita à mão, com a arte e as peças do vault `lnr-data-course` |
| `2018/`, `2024/`, `2026/` | Cópias de arquivo dos sites do Wix, uma pasta por edição, com todas as páginas |
| `2018/m/`, `2024/m/`, `2026/m/` | Versões de celular (em 2018 e 2024 o Wix servia um layout separado; em 2026 o widget de programação muda as margens no celular). O celular é levado para elas sozinho |
| `<edição>/powr-*.html` | Os formulários POWR, como páginas locais que não enviam |
| `assets/` | Imagens, fontes e CSS das cópias do Wix |
| `img/` | Miniaturas das edições, usadas na página inicial |

Todos os links são relativos: o site funciona na raiz de um domínio ou numa subpasta.

### Endereços originais

| Edição | Wix | Aqui |
|---|---|---|
| 2018 | https://neurobucano.wixsite.com/neurobucano1 | `2018/` |
| 2024 | https://neurobucano.wixsite.com/neurobucano | `2024/` |
| 2026 | https://neurobucano.wixsite.com/2026 | `2026/` (a página Palestrantes se chamava `blank` no Wix e continua `blank.html`) |

### O que mudou em relação ao Wix

- Sem o JavaScript do Wix e sem a faixa de anúncio do plano gratuito.
- Os formulários de inscrição de 2018 e de pôsteres de 2018 e 2024 (plugin POWR) aparecem iguais, mas não
  enviam: o botão mostra "Inscrições encerradas". Essas páginas já estavam fora do menu.
- Os mapas do Wix viraram um mapa simples do Google com o endereço escrito na própria página.
- Os menus ☰ do celular foram refeitos com algumas linhas de JavaScript, abrindo os mesmos links.
- Os links internos que no Wix rolavam até uma seção por JavaScript agora são âncoras comuns.

## Como refazer

```bash
bash ferramentas/montar.sh ~/vaults/lnr-data-course/outputs/curso-dados-allen/divulgacao
```

Sem o argumento, refaz só as edições e mantém a arte e as peças do Open Data como estão. Detalhes da
captura e da verificação em [`captura/CAPTURA.md`](captura/CAPTURA.md). A arte da página do Open Data sai
do mesmo código das peças de divulgação: `fonte/scripts/arte_site.py` no vault `lnr-data-course`.

## Semelhança com o Wix

Medida página a página em `comparacao/` (ver o `README.md` de lá): mesma altura, mesmo texto e mesmas
imagens nas 22 páginas, com diferença de pixels abaixo de 0,3% na maioria. A única diferença deliberada é
o mapa da home de 2026.

## Como publicar

**Publicado em https://neurobucano.github.io** desde 2026-12-08 (horário de Recife), pelo repositório
`neurobucano/neurobucano.github.io`. O workflow `.github/workflows/pages.yml` publica a pasta `site/` a
cada push na `main`, em um ou dois minutos. Em Settings → Pages, a origem é "GitHub Actions"; o ambiente
`github-pages` aceita deploy só da `main`. Para um domínio próprio, preencher "Custom domain" e criar no DNS os quatro
registros A (`185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`) e o CNAME
`www` apontando para `<organização>.github.io`.

**Qualquer servidor de arquivos estáticos.** Basta servir a pasta `site/`. No Caddy:

```
neurobucano.com.br {
    root * /srv/neurobucano/site
    file_server
    encode gzip
}
```

## Pendências

Em `PENDENCIAS.md`.

#!/usr/bin/env python3
"""Monta o site a partir de dados/*.json: capa com o mapa, 53 páginas de cidade, feeds e páginas de apoio."""
import json, re
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape as E
from pathlib import Path
from urllib.parse import quote
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "coleta"))
import nacional

R = Path(__file__).resolve().parent
BRT = timezone(timedelta(hours=-3))
AGORA = datetime.now(BRT)
HOJE = AGORA.date()
URL = (R / "dados" / "endereco.txt").read_text().strip()      # endereço público, com / no fim
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
REGIOES = [("Norte", "AC AP AM PA RO RR TO"), ("Nordeste", "AL BA CE MA PB PE PI RN SE"), ("Centro-Oeste", "DF GO MT MS"),
           ("Sudeste", "ES MG RJ SP"), ("Sul", "PR RS SC")]
JANELA = 7       # dias de notícia na página
ANTES = 30       # sem nada na janela, mostra as últimas até este limite, com aviso


def le(n, padrao=None):
    p = R / "dados" / n
    return json.loads(p.read_text()) if p.exists() else padrao


NAC = le("nacional.json", [])
CID, NOT, SIT, TMP, MAPA = le("cidades.json"), le("noticias.json", []), le("situacao.json", {}), le("tempo.json"), le("mapa.json")
V = str(int(AGORA.timestamp()))

ICO = {
    "sol": '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    "parcial": '<path d="M12 3v1.5M4.9 5.9l1 1M3 13h1.5M15.6 8.2A4.5 4.5 0 1 0 8 13.2"/><path d="M9.5 20h7.5a3.5 3.5 0 0 0 .3-7 5 5 0 0 0-9.5 1.3A2.9 2.9 0 0 0 9.5 20z"/>',
    "nuvem": '<path d="M7 19h10a4 4 0 0 0 .5-8 6 6 0 0 0-11.4 1.6A3.3 3.3 0 0 0 7 19z"/>',
    "chuva": '<path d="M7 15h10a4 4 0 0 0 .5-8A6 6 0 0 0 6.1 8.6 3.3 3.3 0 0 0 7 15z"/><path d="M8.5 18l-1 3M12.5 18l-1 3M16.5 18l-1 3"/>',
    "raio": '<path d="M7 14h10a4 4 0 0 0 .5-8A6 6 0 0 0 6.1 7.6 3.3 3.3 0 0 0 7 14z"/><path d="M12.5 13l-2.5 4h4l-2.5 4.5"/>',
    "nevoa": '<path d="M4 8h16M4 12h11M18 12h2M4 16h3M10 16h10"/>',
    "alerta": '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.4v.1"/>',
}
CEU = {0: ("sol", "céu limpo"), 1: ("sol", "quase sem nuvens"), 2: ("parcial", "parcialmente nublado"), 3: ("nuvem", "nublado"), 45: ("nevoa", "neblina"), 48: ("nevoa", "neblina")}


def ico(n):
    return f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">{ICO[n]}</svg>'


def ceu(cod):
    if cod in CEU:
        return CEU[cod]
    if cod >= 95:
        return "raio", "trovoadas"
    if cod in (71, 73, 75, 77, 85, 86):
        return "chuva", "neve"
    return "chuva", {51: "garoa", 53: "garoa", 55: "garoa", 61: "chuva fraca", 63: "chuva", 65: "chuva forte", 80: "pancadas de chuva", 81: "pancadas de chuva", 82: "pancadas fortes"}.get(cod, "chuva")


def dt(s):
    return datetime.fromisoformat(s).astimezone(BRT)


def dia_curto(d):
    return f"{DIAS[d.weekday()]}, {d.day} de {MES[d.month - 1]}"


def frase(t):
    d, ps = t["dias"][0], t["periodos"]
    p = max(ps, key=lambda x: (x["prob"], x["mm"]))
    art = {"manhã": "de manhã", "tarde": "à tarde", "noite": "à noite"}[p["nome"]]
    if p["prob"] >= 60 and d["mm"] >= 1:
        f = f"Leve guarda-chuva: chuva mais provável {art} ({p['prob']}%)."
        if all(x["prob"] >= 60 for x in ps):
            f = "Leve guarda-chuva: a chance de chuva é alta o dia todo."
    elif p["prob"] >= 30:
        f = f"Pode chover {art} ({p['prob']}%)."
    else:
        f = "Sem chuva prevista para hoje."
    if d["max"] >= 35:
        f += f" Calor forte, até {d['max']} °C."
    elif d["uv"] >= 11 and p["prob"] < 60:
        f += " Sol muito forte: proteja a pele."
    return f


SIMBOLO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.8a8 8 0 0 0-8 8c0 5.8 8 12.4 8 12.4s8-6.6 8-12.4a8 8 0 0 0-8-8z" fill="#FACC15"/><path d="M8 13V8.6l4-2.7 4 2.7V13z" fill="#1a1206"/></svg>'
OURO = '<linearGradient id="ouro" x1="0" y1="0" x2=".75" y2="1"><stop offset="0" stop-color="#fff3b8"/><stop offset=".22" stop-color="#f7cf3c"/><stop offset=".48" stop-color="#d79d12"/><stop offset=".66" stop-color="#f9da5e"/><stop offset="1" stop-color="#9a6a08"/></linearGradient>'


def pagina(raiz, titulo, desc, corpo, caminho, extra="", attrs=""):
    u = URL + caminho
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(titulo)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{u}">
<meta property="og:title" content="{E(titulo)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{u}"><meta property="og:locale" content="pt_BR">
<meta property="og:image" content="{URL}assets/capa.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0c0c10">
<link rel="icon" href="{raiz}assets/icone.svg" type="image/svg+xml">
<link rel="preload" href="{raiz}assets/sora.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{raiz}assets/estilo.css?v={V}">{extra}
</head>
<body data-raiz="{raiz}" {attrs}>
<a class="pula" href="#conteudo">Ir para o conteúdo</a>
<header class="topo"><div class="w">
<a class="marca" href="{raiz or './'}">{SIMBOLO}minhacidade</a>
<nav aria-label="Principal"><a href="{raiz}cidades/">Cidades</a><a href="{raiz}como-funciona/">Como funciona</a><a href="{raiz}prefeituras/">Para prefeituras</a><a href="https://inema.club">INEMA.CLUB</a><button class="tema" type="button">Tema claro</button></nav>
</div></header>
<main id="conteudo">
{corpo}
</main>
<footer><div class="w">
<p>As notícias das cidades são das prefeituras e as nacionais são da <a href="https://agenciabrasil.ebc.com.br/">Agência Brasil</a>: aqui ficam o título e o link para a fonte. A notícia da prefeitura é a versão dela, não uma apuração independente. Previsão do tempo: <a href="https://open-meteo.com/">Open-Meteo</a>. Avisos de tempo severo: <a href="https://alertas2.inmet.gov.br/">INMET</a>.</p>
<p>O minhacidade é um projeto aberto e gratuito do <a href="https://inema.club">INEMA.CLUB</a>, sem vínculo com nenhuma prefeitura.</p>
</div></footer>
<script src="{raiz}assets/app.js?v={V}"></script>
</body>
</html>
"""


def grava(caminho, txt):
    p = R / caminho
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(txt, encoding="utf-8")


def cx(c):
    return round((c["lon"] - MAPA["lon0"]) * MAPA["k"] * MAPA["s"], 1), round((MAPA["lat0"] - c["lat"]) * MAPA["s"], 1)


def mapa_svg():
    br = MAPA["brasil"]
    esp = "".join(f'<path class="esp" d="{br}" transform="translate({i * .8:g} {i * 2})"/>' for i in range(9, 0, -3))
    ufs = "".join(f'<a href="cidades/#uf-{u}" data-uf="{u}" data-nome="{E(m["nome"])}" aria-label="{E(m["nome"])}"><path class="uf" d="{m["d"]}"/></a>' for u, m in MAPA["ufs"].items())
    pts = "".join('<circle class="pt{}" cx="{}" cy="{}" r="{}"/>'.format("" if c["capital"] else " t", *cx(c), 8 if c["capital"] else 6.5) for c in CID)
    return (f'<svg viewBox="0 0 {MAPA["largura"]} {MAPA["altura"] + 20}" role="group" aria-label="Mapa do Brasil dourado. Escolha um estado para ver as cidades."><defs>{OURO}</defs>'
            f'{esp}<path d="{br}" fill="url(#ouro)"/>{ufs}{pts}</svg>')


def silhueta(c):
    d = MAPA["ufs"][c["uf"]]["d"]
    n = [float(x) for x in re.findall(r"-?[\d.]+", d)]
    xs, ys = n[::2], n[1::2]
    x0, y0, w, h = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    e = max(w, h) / 100
    px, py = cx(c)
    esp = "".join(f'<path d="{d}" fill="#5c4206" transform="translate({i * .4 * e:g} {i * e:g})"/>' for i in (3, 2, 1))
    return (f'<svg class="sil" viewBox="{x0 - e:g} {y0 - e:g} {w + 4 * e:g} {h + 5 * e:g}" aria-hidden="true"><defs>{OURO}</defs>{esp}<path d="{d}" fill="url(#ouro)"/>'
            f'<circle cx="{px}" cy="{py}" r="{3.4 * e:g}" fill="#14110a" stroke="#fffbe6" stroke-width="{1.3 * e:g}"/></svg>')


def data_not(n):
    d = dt(n["data"])
    return ("vista em " if n.get("vista") else "") + dia_curto(d.date())


def link(n, t=None):
    return f'<a href="{E(n["url"], quote=True)}" rel="noopener" target="_blank">{E(t or n["titulo"])}</a>'


def main():
    corte = AGORA - timedelta(days=JANELA)
    por, antes = {}, {}
    for n in NOT:
        if dt(n["data"]) >= AGORA - timedelta(days=ANTES) and n["url"].startswith(("http://", "https://")) and "/secretarias/" not in n["url"]:
            (por if dt(n["data"]) >= corte else antes).setdefault((n["uf"], n["cidade"]), []).append(n)
    for c in CID:
        c["rota"] = f'{c["uf"].lower()}/{c["slug"]}/'
        c["estado"] = MAPA["ufs"][c["uf"]]["nome"]
        c["not"] = por.get((c["uf"], c["nome"]), [])
        c["antes"] = [] if c["not"] else antes.get((c["uf"], c["nome"]), [])[:6]
        c["t"] = TMP["cidades"][c["ibge"]]
    tempo_de_hoje = TMP["cidades"][CID[0]["ibge"]]["dias"][0]["dia"] == HOJE.isoformat()
    com = [c for c in CID if c["not"]]
    for c in CID:
        cidade(c, tempo_de_hoje)
    capa(com)
    apoio(com)
    grava("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>{URL}{r}</loc><lastmod>{HOJE}</lastmod></url>" for r in ["", "cidades/", "como-funciona/", "prefeituras/"] + [c["rota"] for c in CID]) + "</urlset>")
    grava("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {URL}sitemap.xml\n")
    grava(".nojekyll", "")
    print(f"{len(CID)} páginas de cidade · {len(com)} com notícia dos últimos {JANELA} dias · edição de {AGORA:%d/%m/%Y %H:%M}")


GRAU = {"grande perigo": 0, "perigo": 1, "perigo potencial": 2}


def avisos_html(c):
    """Uma caixa só, do mais grave para o menos grave; o mesmo aviso em dias seguidos vira uma linha."""
    g = {}
    for a in c["t"]["avisos"]:
        ini, fim = (datetime.strptime(a[k][:16], "%Y-%m-%d %H:%M") for k in ("inicio", "fim"))
        if fim.date() < HOJE:
            continue
        risco = " ".join(a["riscos"]) if isinstance(a["riscos"], list) else str(a["riscos"])
        x = g.setdefault((a["o"], a["sev"].lower()), [ini, fim, risco])
        x[0], x[1] = min(x[0], ini), max(x[1], fim)
    if not g:
        return ""
    li = "".join(f'<li><h3>{E(o)} <span class="mut">({E(sev)})</span></h3><span class="mut peq">até {DIAS[fim.weekday()]}, {fim:%d/%m, %Hh%M}</span><details class="peq"><summary>Ver os riscos</summary><p>{E(risco)}</p></details></li>'
                 for (o, sev), (ini, fim, risco) in sorted(g.items(), key=lambda k: GRAU.get(k[0][1], 3)))
    return f'<div class="al">{ico("alerta")}<div><p class="sora" style="margin:0"><b>Aviso do INMET para a cidade</b></p><ul>{li}</ul></div></div>'


def cidade(c, ok_tempo):
    t, d = c["t"], c["t"]["dias"][0]
    ic, nome_ceu = ceu(d["cod"])
    per = "".join(f'<div><b>{p["nome"]}</b>{p["temp"]} °C<br><span class="mut">{p["prob"]}% de chuva</span></div>' for p in t["periodos"])
    hoje = (f'<div class="hoje"><p class="frase">{E(frase(t))}</p><div class="max">{ico(ic)}<div><b>{d["max"]}°</b> <span class="mut">mínima {d["min"]}°</span><br><span>{nome_ceu}, rajadas de até {d["vento"]} km/h</span></div></div><div class="per">{per}</div></div>'
            if ok_tempo else '<div class="hoje"><p class="frase">A previsão de hoje ainda não chegou.</p><p class="mut">A próxima leitura sai na edição seguinte.</p></div>')
    sobre = "Capital " + {"DF": "do Brasil"}.get(c["uf"], f'· {c["estado"]}') if c["capital"] else f'{c["conhecida"]} · {c["estado"]}'
    av = avisos_html(c)
    acao = [n for n in c["not"] if n["acao"]][:5]
    bloco_acao = ""
    if acao:
        bloco_acao = '<div class="aten" id="atencao"><h2>Pede a sua atenção</h2><p class="mut peq">Prazo, inscrição, interdição ou mudança de horário citados no título.</p><ul>' + "".join(
            f'<li><h3>{link(n)}</h3><div class="meta"><span>{data_not(n)}</span><span>{E(n["tema"])}</span></div></li>' for n in acao) + "</ul></div>"
    site = f'https://{c["dominio"]}/'
    if c["not"]:
        temas = Counter(n["tema"] for n in c["not"])
        filtro = ""
        if len(temas) > 1 and len(c["not"]) > 4:
            filtro = '<div class="filtro" role="group" aria-label="Filtrar por assunto"><button type="button" aria-pressed="true" data-t="">Tudo</button>' + "".join(
                f'<button type="button" aria-pressed="false" data-t="{E(k)}">{E(k)} ({v})</button>' for k, v in temas.most_common()) + "</div>"
        lis = "".join(f'<li{" class=prim" if i == 0 else ""} data-t="{E(n["tema"])}"><h3>{link(n)}</h3>{f"<p>{E(n["resumo"])}</p>" if n["resumo"] else ""}<div class="meta"><span>{data_not(n)}</span><span>{E(n["tema"])}</span>{link(n, "Ler na prefeitura")}</div></li>'
                      for i, n in enumerate(c["not"]))
        noticias = f'<h2 id="noticias">O que a prefeitura publicou</h2>{filtro}<ul class="not">{lis}</ul>'
    elif c["antes"]:
        lis = "".join(f'<li><h3>{link(n)}</h3>{f"<p>{E(n["resumo"])}</p>" if n["resumo"] else ""}<div class="meta"><span>{data_not(n)}</span><span>{E(n["tema"])}</span>{link(n, "Ler na prefeitura")}</div></li>' for n in c["antes"])
        noticias = (f'<h2 id="noticias">As últimas que lemos da prefeitura</h2><p class="mut">Não encontramos notícia dos últimos {JANELA} dias. Estas são mais antigas: confira a data, porque um prazo pode já ter passado.</p>'
                    f'<ul class="not antes">{lis}</ul><p><a href="{site}" target="_blank" rel="noopener">Abrir o site da prefeitura</a></p>')
    else:
        u = SIT.get(f'{c["uf"]}/{c["nome"]}', {}).get("ultima")
        noticias = (f'<h2 id="noticias">O que a prefeitura publicou</h2><div class="vazio"><h3>Nenhuma notícia dos últimos {JANELA} dias por aqui</h3>'
                    f'<p>O nosso leitor não encontrou notícia com data recente no site da prefeitura. Isso não quer dizer que nada aconteceu: alguns sites não deixam a leitura automática.{f" A última que lemos é de {dia_curto(dt(u).date())}." if u else ""}</p><a href="{site}" target="_blank" rel="noopener">Abrir o site da prefeitura</a></div>')
    sem = "".join('<tr><td>{}</td><td>{} <span class="mut">{}%</span></td><td>{}° <span class="mut">{}°</span></td></tr>'.format(
        "hoje" if i == 0 and ok_tempo else DIAS[datetime.fromisoformat(x["dia"]).weekday()], ico(ceu(x["cod"])[0]), x["prob"], x["max"], x["min"]) for i, x in enumerate(t["dias"]))
    outras = [o for o in CID if o["uf"] == c["uf"] and o is not c]
    zap = "https://wa.me/?text=" + quote(f'{c["nome"]} hoje: notícias da prefeitura e previsão do tempo. {URL}{c["rota"]}')
    corpo = f"""<div class="velha" id="velha" hidden><div class="w">Esta é a edição de {dia_curto(HOJE)}. A de hoje ainda não saiu.</div></div>
<div class="w chega"><div class="nome">{silhueta(c)}<div><h1>{E(c["nome"])}</h1><p class="conh">{E(sobre)}</p><p class="ed">Edição de {dia_curto(HOJE)}, às {AGORA:%Hh%M} (Brasília)</p></div></div>{hoje}</div>
<div class="w">{av}</div>
<section class="w col"><div>{bloco_acao}{noticias}</div>
<aside><div><h2>Próximos 7 dias</h2><table class="sem"><caption class="mut peq" style="text-align:left;padding-bottom:8px">Chance de chuva, máxima e mínima</caption><tbody>{sem}</tbody></table></div>
<div><h2>Telefones</h2><ul class="tel"><li><a href="tel:190">Polícia Militar <b>190</b></a></li><li><a href="tel:192">SAMU <b>192</b></a></li><li><a href="tel:193">Bombeiros <b>193</b></a></li><li><a href="tel:199">Defesa Civil <b>199</b></a></li></ul></div>
<div><h2>Reclamar</h2><p class="mut peq">Canais fora do minhacidade.</p><p><a href="https://falabr.cgu.gov.br/" target="_blank" rel="noopener">Fala.BR (ouvidorias públicas)</a></p><p><a href="https://www.consumidor.gov.br/" target="_blank" rel="noopener">Consumidor.gov.br (empresas)</a></p><p><a href="https://www.reclameaqui.com.br/" target="_blank" rel="noopener">Reclame Aqui (empresas)</a></p></div>
<div><h2>Mais</h2><p><a href="{site}" target="_blank" rel="noopener">Site da prefeitura</a></p><p><a href="{zap}" target="_blank" rel="noopener">Enviar esta página no WhatsApp</a></p><p><a href="feed.xml">Receber por RSS</a></p>{"".join(f'<p><a href="../../{o["rota"]}">Ver {E(o["nome"])}</a></p>' for o in outras)}</div></aside></section>"""
    desc = f'Notícias da prefeitura de {c["nome"]} ({c["uf"]}) e previsão do tempo, atualizadas toda manhã.'
    grava(c["rota"] + "index.html", pagina("../../", f'{c["nome"]} ({c["uf"]}): notícias da prefeitura e tempo hoje', desc, corpo, c["rota"],
          '\n<link rel="alternate" type="application/rss+xml" title="RSS" href="feed.xml">', f'data-edicao="{HOJE}" data-cidade="{E(c["nome"])}" data-url="{c["rota"]}"'))
    itens = "".join(f'<item><title>{E(n["titulo"])}</title><link>{E(n["url"])}</link><guid>{E(n["url"])}</guid><description>{E(n["resumo"])}</description><pubDate>{dt(n["data"]).strftime("%a, %d %b %Y %H:%M:%S %z")}</pubDate></item>' for n in c["not"])
    grava(c["rota"] + "feed.xml", f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>minhacidade: {E(c["nome"])}</title><link>{URL}{c["rota"]}</link><description>{E(desc)}</description><language>pt-br</language>{itens}</channel></rss>')


def alertas_pais():
    """Só o que é perigo de verdade, um bloco por tipo de evento, com as cidades atingidas."""
    ev = {}
    for c in CID:
        for a in c["t"]["avisos"]:
            g = GRAU.get(a["sev"].lower(), 3)
            if g > 1 or a["fim"][:10] < HOJE.isoformat():
                continue
            x = ev.setdefault((g, a["o"]), {"sev": a["sev"], "cid": {}})
            x["cid"][c["rota"]] = f'{c["nome"]} ({c["uf"]})'
    if not ev:
        return ""
    li = "".join(f'<li><h3>{E(o)} <span class="mut">({E(x["sev"].lower())})</span></h3><span class="peq">' + ", ".join(f'<a href="{r}">{E(n)}</a>' for r, n in x["cid"].items()) + "</span></li>"
                 for (g, o), x in sorted(ev.items()))
    return f'<div class="al">{ico("alerta")}<div><p class="sora" style="margin:0"><b>Tempo perigoso hoje, segundo o INMET</b></p><ul>{li}</ul></div></div>'


def brasil_html():
    """Os graves primeiro, depois o mais novo. Curto de propósito."""
    recentes = [n for n in NAC if dt(n["data"]) >= AGORA - timedelta(hours=48)]
    graves = [n for n in recentes if nacional.grave(n["titulo"])][:4]
    lista = graves + [n for n in recentes if n not in graves and not nacional.grave(n["titulo"]) and nacional.serve(n["titulo"])][:5 - len(graves)]
    if not lista:
        return ""
    li = "".join(f'<li><div><span class="onde">{"Urgente" if n in graves else "Brasil"}</span>{dia_curto(dt(n["data"]).date())}</div><div><h3>{link(n)}</h3><span class="mut peq">Agência Brasil</span></div></li>' for n in lista)
    return f'<section class="w" id="brasil"><h2>No Brasil</h2><p class="mut">O que interessa a todo mundo: tragédias e emergências, e o que mexe com a vida de quase todo mundo.</p><ul class="avisa">{li}</ul></section>'


def busca_lista():
    return [{"n": c["nome"], "e": c["estado"], "u": c["uf"], "l": c["rota"], "t": f'{c["t"]["dias"][0]["max"]}° / {c["t"]["dias"][0]["min"]}°'} for c in CID]


def capa(com):
    al = alertas_pais()
    corpo = f"""<div class="velha" id="velha" hidden><div class="w">Esta é a edição de {dia_curto(HOJE)}. A de hoje ainda não saiu.</div></div>
<div class="w capa"><div>
<h1>O que acontece na sua cidade, sem procurar em dez lugares</h1>
<p class="lead">Aqui fica só o destaque do país. Escolha a sua cidade para ver os avisos da prefeitura, o tempo e os telefones de emergência.</p>
<div class="busca"><label for="busca">Qual é a sua cidade?</label><input id="busca" type="search" autocomplete="off" placeholder="Digite a cidade ou o estado"><ul id="achadas" hidden></ul></div>
<p class="minha mut" id="minha"></p>
<p><a href="cidades/">Ver as 53 cidades do piloto</a></p>
</div>
<div class="mapa">{mapa_svg()}<div class="ficha" id="ficha" aria-live="polite"><b>Toque num estado</b><span style="white-space:normal">O mapa mostra as 53 cidades do piloto.</span></div></div></div>
{f'<section class="w">{al}</section>' if al else ""}
{brasil_html()}
<script>window.CIDADES={json.dumps(busca_lista(), ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>"""
    grava("index.html", pagina("", "minhacidade: os destaques do dia e a sua cidade", "Destaques do Brasil, tempo perigoso e os avisos da prefeitura da sua cidade, toda manhã. Grátis.", corpo, "", attrs=f'data-edicao="{HOJE}"'))
    todas(com)


def todas(com):
    regs = ""
    for nome, ufs in REGIOES:
        cards = ""
        for uf in ufs.split():
            for i, c in enumerate([x for x in CID if x["uf"] == uf]):
                d = c["t"]["dias"][0]
                txt = E(c["not"][0]["titulo"]) if c["not"] else "Sem notícia recente da prefeitura; veja o tempo."
                cards += f'<a href="../{c["rota"]}"{f" id=uf-{uf}" if i == 0 else ""}><b>{E(c["nome"])}<small>{uf}{" · capital" if c["capital"] else ""}</small></b><span class="t">{ico(ceu(d["cod"])[0])}{d["max"]}° <span class="mut">{d["min"]}°</span></span><span class="m">{txt}</span></a>'
        regs += f'<div class="regiao"><h3>{nome}</h3><div class="cid">{cards}</div></div>'
    corpo = f"""<section class="w" id="cidades"><h1>As 53 cidades do piloto</h1><p class="mut">As 27 capitais e uma cidade turística de cada estado. Nesta edição, {len(com)} têm notícia dos últimos {JANELA} dias; as outras mostram a previsão do tempo.</p>{regs}</section>"""
    grava("cidades/index.html", pagina("../", "minhacidade: as 53 cidades do piloto", "Escolha a sua cidade: avisos da prefeitura e previsão do tempo.", corpo, "cidades/"))


def apoio(com):
    linhas = "".join(f'<tr><td><a href="../{c["rota"]}">{E(c["nome"])}</a> ({c["uf"]})</td><td>{len(c["not"]) or "nenhuma"}</td><td>{dia_curto(dt(c["not"][0]["data"]).date()) if c["not"] else "sem notícia recente lida"}</td></tr>' for c in CID)
    corpo = f"""<article class="w texto"><h1>Como o minhacidade funciona</h1>
<p>Toda manhã um programa visita o site oficial de cada prefeitura do piloto, lê as notícias novas e monta uma página por cidade. Ninguém reescreve o que a prefeitura disse.</p>
<h2>A capa</h2><p>Na capa ficam só o tempo perigoso apontado pelo INMET e até 5 notícias da Agência Brasil: emergências e o que mexe com a vida de quase todo mundo. A escolha e o aviso de “Urgente” são automáticos, por palavras do título, e podem errar.</p>
<h2>O que entra nas cidades</h2><p>Só notícia do site oficial, com data dos últimos {JANELA} dias. Quando não há nenhuma, mostramos as últimas de até {ANTES} dias, com esse aviso. Mostramos o título, um trecho curto e o link para ler tudo na prefeitura. Não copiamos o texto inteiro nem as fotos.</p>
<h2>O que é “Pede a sua atenção”</h2><p>São as notícias cujo título fala em prazo, inscrição, vacina, interdição ou mudança de horário. A escolha é automática, por palavras, e pode errar.</p>
<h2>De quem é a informação</h2><p>A notícia é a versão da prefeitura, sem ouvir o outro lado. Para apuração independente, procure também os jornais da sua cidade.</p>
<h2>E a previsão do tempo</h2><p>Os números vêm do Open-Meteo e os avisos de tempo severo vêm do INMET. Em emergência, siga a Defesa Civil: telefone 199.</p>
<h2>O que lemos nesta edição</h2><p>{len(com)} das {len(CID)} cidades têm notícia recente. Alguns sites não mostram a data ou bloqueiam a leitura automática.</p>
<div class="rola"><table class="tab"><thead><tr><th>Cidade</th><th>Notícias</th><th>Mais recente</th></tr></thead><tbody>{linhas}</tbody></table></div></article>"""
    grava("como-funciona/index.html", pagina("../", "Como o minhacidade funciona", "De onde vêm as notícias e a previsão do tempo, e o que fica de fora.", corpo, "como-funciona/"))
    corpo = f"""<article class="w texto"><h1>Para prefeituras</h1>
<p>A sua cidade pode aparecer aqui sem custo e sem cadastro. Basta publicar as notícias no site oficial, com data.</p>
<h2>Como ajudar o leitor automático</h2><p>Um feed RSS no site resolve. Sem ele, ajudam uma página de notícias aberta, com a data visível em cada texto.</p>
<h2>Envio por e-mail: em preparação</h2><p>Estamos preparando um endereço para receber notícias direto da prefeitura. Ele ainda não está no ar. Quando estiver, valerá assim:</p>
<ul><li>só é aceito e-mail do domínio oficial daquela prefeitura, como <b>@campinas.sp.gov.br</b>;</li><li>a mensagem precisa passar na conferência de assinatura, que barra remetente falsificado;</li><li>o assunto vira o título, e o texto vira a notícia, com o aviso “enviada pela prefeitura”.</li></ul>
<h2>Achou um erro?</h2><p>Avise na <a href="https://github.com/inematds/minhacidade/issues">página do projeto</a>, com o endereço da notícia.</p></article>"""
    grava("prefeituras/index.html", pagina("../", "Para prefeituras: como aparecer no minhacidade", "O que a prefeitura precisa publicar para as notícias da cidade entrarem no minhacidade.", corpo, "prefeituras/"))


if __name__ == "__main__":
    main()

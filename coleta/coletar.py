#!/usr/bin/env python3
"""Varre os sites oficiais das prefeituras e guarda as notícias recentes.

uso: python3 coleta/coletar.py [--so "Gramado,Bonito"] [--dias 7]

Regras:
- só entra notícia com DATA conhecida e recente; sem data, fica de fora;
- guarda título, resumo curto e link da fonte, nunca o texto inteiro nem a foto;
- respeita o robots.txt e faz um pedido por vez em cada site;
- cidade que falhou aparece em dados/situacao.json com o motivo.
"""
import argparse, html, json, re, time, unicodedata, urllib.error, urllib.request, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

from lxml import etree, html as lhtml

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"
UA = "Mozilla/5.0 (compatible; leitor-de-noticias/1.0)"
BRT = timezone(timedelta(hours=-3))
AGORA = datetime.now(BRT)
TETO_CIDADE = 42          # segundos por cidade
MAX_ARTIGOS = 10          # páginas de notícia abertas por cidade
GUARDA_DIAS = 30
MESES = {m: i + 1 for i, m in enumerate(
    "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split())}
MESES["marco"] = 3
MESES3 = {m[:3]: n for m, n in MESES.items()}

TEMAS = [
    ("Saúde", r"sa[uú]de|vacina|ubs\b|upa\b|hospital|dengue|m[eé]dic|samu|consulta|exame"),
    ("Educação", r"escola|educa[cç]|matr[ií]cula|creche|aluno|professor|estudante|enem"),
    ("Trânsito e obras", r"tr[aâ]nsito|interdi|obra|pavimenta|asfalt|[oô]nibus|transporte|ponte|avenida|drenagem|viaduto|ciclovia"),
    ("Emprego e cursos", r"emprego|vaga|sine\b|concurso|processo seletivo|curso|capacita|est[aá]gio|empreended"),
    ("Cultura e turismo", r"cultura|festival|show|r[eé]veillon|carnaval|turis|museu|teatro|m[uú]sica|exposi|natal\b.*(luz|encant)|feira|praia"),
    ("Impostos e serviços", r"iptu|imposto|tribut|taxa|boleto|nota fiscal|refis|d[ií]vida|expediente|atendimento|hor[aá]rio|funcionamento|coleta de lixo|abre e fecha"),
    ("Assistência", r"assist[eê]ncia social|cras\b|bolsa fam|cadastro [uú]nico|cad[uú]nico|minha casa|moradia|acolhi|idoso|mulher"),
    ("Meio ambiente", r"ambient|reciclag|[aá]rvore|parque|defesa civil|chuva|temporal|animal|castra"),
    ("Esporte", r"esport|corrida|futebol|campeonato|atleta|gin[aá]sio"),
]
# Notícia em que a pessoa pode ou precisa fazer algo.
ACAO = re.compile(
    r"inscri[cç][aã]o|inscri[cç][oõ]es|inscrev|matr[ií]cula|rematr|vacina[cç]|prazo|at[eé] (o )?dia|[uú]ltim[oa]s? dias?|"
    r"concurso|processo seletivo|vagas|iptu|refis|interdi|desvio|expediente|funcionamento|hor[aá]rio|ponto facultativo|"
    r"abertas?|agendamento|cadastr|plant[aã]o|coleta de lixo|abre e fecha|segunda via|recesso|desconto", re.I)
# Serviço do governo para ele mesmo: não é notícia para o morador.
RUIDO = re.compile(
    r"^(diário oficial|extrato|edital de convoca|aviso de licita|preg[aã]o|portaria|decreto n|dispensa de|chamamento p|"
    r"leia mais|saiba mais|ver mais|veja mais|todas as not|mais not|not[ií]cias?$|acess|cookies|pol[ií]tica de|termos de|mapa do site|"
    r"portal da transpar|carta de servi|ouvidoria)", re.I)


def limpa(t):
    t = html.unescape(html.unescape(t or ""))
    if "<" in t:
        t = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", t, flags=re.I)
        t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"[\u200b\ufeff\xad]", "", t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def sem_acento(t):
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()


def resumo(t, titulo="", n=260):
    t = limpa(t)
    t = re.sub(r"(The post .{0,300}|O post .{0,300}apareceu primeiro.*|Leia mais.*|Continue lendo.*|\[(…|\.\.\.|&hellip;)\].*)$", "", t).strip()
    if titulo and sem_acento(t).startswith(sem_acento(titulo)):
        t = t[len(titulo):].lstrip(" -–—:.|")
    if len(t) <= n:
        return t
    c = t[:n]
    p = max(c.rfind(". "), c.rfind("! "), c.rfind("? "))
    return c[:p + 1] if p > 110 else c[:c.rfind(" ")].rstrip(",;:") + "…"


def data_de(t):
    """Primeira data reconhecível no texto, no horário de Brasília. Sem data plausível: None."""
    if not t:
        return None
    t = t.strip()
    try:
        d = parsedate_to_datetime(t)
        return (d if d.tzinfo else d.replace(tzinfo=BRT)).astimezone(BRT)
    except Exception:
        pass
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::\d\d(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)?)?", t)
    if m:
        try:
            tz = BRT
            if m[6] == "Z":
                tz = timezone.utc
            elif m[6]:
                h, mi = int(m[6][1:3]), int(m[6][-2:])
                tz = timezone((1 if m[6][0] == "+" else -1) * timedelta(hours=h, minutes=mi))
            return datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 12), int(m[5] or 0), tzinfo=tz).astimezone(BRT)
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](20\d\d)(?:\D{1,8}(\d{1,2})[:h](\d\d))?", t)
    if m:
        try:
            return datetime(int(m[3]), int(m[2]), int(m[1]), int(m[4] or 12), int(m[5] or 0), tzinfo=BRT)
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})º?\s+(?:de\s+)?([a-zç]{3,9})\.?,?\s+(?:de\s+)?(20\d\d)", t, re.I)
    if m:
        k = m[2].lower()
        mes = MESES.get(k) or MESES3.get(k[:3])
        if mes:
            try:
                return datetime(int(m[3]), mes, int(m[1]), 12, 0, tzinfo=BRT)
            except ValueError:
                pass
    return None


class Site:
    """Um site por cidade: um pedido por vez, com pausa, robots.txt e teto de tempo."""

    def __init__(self, fim):
        self.fim, self.robos = fim, {}

    def pode(self, url):
        p = urlsplit(url)
        raiz = f"{p.scheme}://{p.netloc}"
        if raiz not in self.robos:
            rp = urllib.robotparser.RobotFileParser()
            try:
                txt = self._abre(raiz + "/robots.txt", 6)[1].decode("utf-8", "replace")
                rp.parse(txt.splitlines() if "<html" not in txt.lower() else [])
            except Exception:
                rp.parse([])
            self.robos[raiz] = rp
        return self.robos[raiz].can_fetch(UA, url)

    def _abre(self, url, t):
        p = urlsplit(url)
        from urllib.parse import quote
        url = urlunsplit((p.scheme, p.netloc, quote(p.path, safe="/%:@,;+=()!$'*~-._"), quote(p.query, safe="=&%/?:@,;+()!$'*~-._"), ""))
        r = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Language": "pt-BR,pt"})
        with urllib.request.urlopen(r, timeout=t) as x:
            return x.geturl(), x.read(2_500_000), x.headers.get("content-type", "")

    def abre(self, url, t=12):
        if time.time() > self.fim:
            raise TimeoutError("teto de tempo da cidade")
        if not self.pode(url):
            raise PermissionError("robots.txt não permite")
        time.sleep(0.4)
        return self._abre(url, t)


def le_feed(bruto, base):
    try:
        x = etree.fromstring(bruto, etree.XMLParser(recover=True, huge_tree=False, resolve_entities=False, no_network=True))
    except Exception:
        return []
    if x is None:
        return []
    saida = []
    for it in [e for e in x.iter() if isinstance(e.tag, str) and etree.QName(e).localname in ("item", "entry")][:60]:
        c = {}
        for f in it:
            if not isinstance(f.tag, str):
                continue
            k = etree.QName(f).localname
            v = f.get("href") if k == "link" and f.get("href") else "".join(f.itertext())
            c.setdefault(k, (v or "").strip())
        saida.append({"titulo": limpa(c.get("title")), "url": urljoin(base, c.get("link") or c.get("guid") or ""),
                      "resumo": c.get("description") or c.get("summary") or c.get("encoded") or c.get("content") or "",
                      "data": data_de(c.get("pubDate") or c.get("published") or c.get("date") or c.get("updated"))})
    return [i for i in saida if i["titulo"] and i["url"].startswith("http")]


def arvore(bruto, ctype=""):
    m = re.search(rb'charset=["\']?([\w-]+)', bruto[:3000]) or re.search(rb"charset=([\w-]+)", ctype.encode())
    enc = m[1].decode().lower() if m else "utf-8"
    try:
        txt = bruto.decode(enc)
    except Exception:
        txt = bruto.decode("utf-8", "replace")
    return lhtml.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", txt))


def candidatos(doc, base):
    """Links da página que parecem notícia, na ordem em que aparecem."""
    host = ".".join(urlsplit(base).netloc.split(".")[-4:])
    visto, sai = set(), []
    for a in doc.iter("a"):
        u = urljoin(base, (a.get("href") or "").strip()).split("#")[0]
        p = urlsplit(u)
        if not u.startswith("http") or u in visto or host not in p.netloc:
            continue
        if re.search(r"\.(pdf|jpe?g|png|webp|docx?|xlsx?|zip|mp4)$", p.path, re.I) or re.search(r"/(tag|category|categoria|author|page|login|servicos?)/", p.path):
            continue
        ultimo = [s for s in p.path.split("/") if s][-1:] or [""]
        marca = re.search(r"not[ií]cia|materia|news|/post|/blog|/artigo|/20\d\d/", p.path + "?" + p.query, re.I)
        slug = len(re.findall(r"[-_]", ultimo[0])) >= 4
        ident = bool(re.search(r"\d{3,}", p.path + p.query))
        if not ((marca and (slug or ident)) or slug):
            continue
        visto.add(u)
        sai.append((0 if marca else 1, len(sai), u, limpa(a.text_content()) or limpa(a.get("title"))))
    sai.sort()
    return [(u, t) for _, _, u, t in sai]


def le_artigo(site, url, rotulo=""):
    u, bruto, ct = site.abre(url, 10)
    d = arvore(bruto, ct)
    meta = {}
    for m in d.iter("meta"):
        k = (m.get("property") or m.get("name") or m.get("itemprop") or "").lower()
        if k and m.get("content"):
            meta.setdefault(k, m.get("content"))
    cru = bruto.decode("utf-8", "replace")
    ld = re.search(r'"datePublished"\s*:\s*"([^"]+)"', cru)
    quando = None
    for v in (meta.get("article:published_time"), ld and ld[1], meta.get("datepublished"), meta.get("dc.date"), meta.get("date")):
        quando = quando or data_de(v)
    hs = [limpa(h.text_content()) for h in d.iter("h1") if len(limpa(h.text_content())) > 18]
    titulo = hs[0] if hs else limpa(meta.get("og:title"))
    if len(titulo) < 18:
        titulo = rotulo if len(rotulo) >= 18 else limpa(d.findtext(".//title"))
    for s in d.xpath("//script|//style|//nav|//header[.//nav]|//footer"):
        s.drop_tree()
    corpo = re.sub(r"\s+", " ", d.text_content())
    if not quando:
        for t in d.iter("time"):
            quando = quando or data_de(t.get("datetime")) or data_de(limpa(t.text_content()))
    if not quando:
        i = corpo.find(titulo[:40]) if titulo else -1
        ini = max(0, i - 250) if i >= 0 else 0
        quando = data_de(corpo[ini:ini + 1100])
    txt = limpa(meta.get("og:description") or meta.get("description"))
    paras = [limpa(p.text_content()) for p in d.iter("p")]
    paras = [p for p in paras if len(p) > 90 and not re.search(r"cookie|javascript|todos os direitos", p, re.I)]
    if paras and (len(txt) < 70 or sem_acento(txt)[:30] == sem_acento(titulo)[:30] or re.search(r"site oficial|portal (oficial )?d[ae]|prefeitura municipal de [\w ]+$", txt, re.I)):
        txt = paras[0]
    return {"titulo": titulo, "url": u.split("#")[0], "resumo": txt, "data": quando}


def varre(c, conhecidas, dias):
    """Tenta, na ordem: fontes fixas da cidade, feed do site, lista de notícias."""
    fim = time.time() + TETO_CIDADE
    site, corte = Site(fim), AGORA - timedelta(days=dias)
    erros, melhor, via = [], [], None

    def fresca(i):
        return bool(i["data"]) and corte <= i["data"] <= AGORA + timedelta(hours=14)

    def tenta_feed(u):
        fu, b, _ = site.abre(u, 10)
        return le_feed(b, fu) if re.search(rb"<(rss|feed|rdf)", b[:3000], re.I) else []

    def tenta_lista(u):
        fu, b, ct = site.abre(u)
        sai = []
        for url, rot in candidatos(arvore(b, ct), fu)[:MAX_ARTIGOS + 6]:
            if len(sai) >= MAX_ARTIGOS or time.time() > fim:
                break
            if RUIDO.search(rot or ""):
                continue
            if url in conhecidas:
                k = conhecidas[url]
                sai.append({**k, "data": data_de(k["data"])})
                continue
            try:
                sai.append(le_artigo(site, url, rot))
            except Exception:
                pass
        return sai

    def usa(itens, rotulo):
        nonlocal melhor, via
        boas = [i for i in itens if fresca(i)]
        if len(boas) > len(melhor):
            melhor, via = boas, rotulo
        return len(boas)

    for f in c.get("fontes", []):
        try:
            usa(tenta_feed(f["url"]) if f["tipo"] == "feed" else tenta_lista(f["url"]), f["url"])
        except Exception as e:
            erros.append(f"{type(e).__name__}: {str(e)[:60]}")
    if not melhor:
        doms = [c["dominio"]] if c["dominio"].count(".") > 3 or c["dominio"].startswith("prefeitura") else ["www." + c["dominio"], c["dominio"]]
        base = doc = None
        for d in doms:
            try:
                fu, b, ct = site.abre(f"https://{d}/")
                base, doc = fu, arvore(b, ct)
                break
            except Exception as e:
                erros.append(f"{type(e).__name__}: {str(e)[:60]}")
        if base:
            raiz = "{0.scheme}://{0.netloc}".format(urlsplit(base))
            feeds = [urljoin(base, l.get("href")) for l in doc.iter("link") if "rss" in (l.get("type") or "") or "atom" in (l.get("type") or "")]
            feeds = [f for f in feeds if "comment" not in f and "coment" not in f] + [raiz + x for x in ("/feed/", "/noticias/feed/", "/rss", "/rss.xml")]
            for f in list(dict.fromkeys(feeds))[:6]:
                try:
                    if usa(tenta_feed(f), f) >= 3:
                        break
                except Exception:
                    pass
            if len(melhor) < 3:
                lista = [urljoin(base, a.get("href")) for a in doc.iter("a")
                         if re.search(r"/(noticias?|imprensa|news)/?(\?.*)?$", a.get("href") or "", re.I)]
                for u in list(dict.fromkeys(lista + [raiz + "/noticias", base]))[:4]:
                    try:
                        if usa(tenta_lista(u), u) >= 3:
                            break
                    except Exception as e:
                        erros.append(f"{type(e).__name__}: {str(e)[:60]}")
    sai, tit = [], set()
    for i in sorted(melhor, key=lambda i: i["data"], reverse=True):
        t = re.sub(r"\s*[|–-]\s*(Prefeitura|Portal|Munic[ií]pio)\b.*$", "", limpa(i["titulo"]))
        k = sem_acento(t)[:70]
        if len(t) < 18 or RUIDO.search(t) or k in tit:
            continue
        tit.add(k)
        r = resumo(i["resumo"], t)
        tx = sem_acento(t + " " + r)
        # o título decide o tema; o resumo só entra quando o título não diz
        tema = next((n for n, p in TEMAS if re.search(p, t, re.I)), None) or next((n for n, p in TEMAS if re.search(p, r, re.I)), "Cidade")
        sai.append({"uf": c["uf"], "cidade": c["nome"], "titulo": t, "resumo": r, "url": i["url"],
                    "data": i["data"].isoformat(timespec="minutes"), "tema": tema,
                    "acao": bool(ACAO.search(t)), "origem": "site"})
    motivo = None if sai else (erros[-1] if erros and not via else "site no ar, sem notícia com data nos últimos dias")
    return c, sai, via, motivo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--so", default="")
    ap.add_argument("--dias", type=int, default=7)
    a = ap.parse_args()
    cidades = json.loads((DADOS / "cidades.json").read_text())
    so = {sem_acento(x.strip()) for x in a.so.split(",") if x.strip()}
    alvo = [c for c in cidades if not so or sem_acento(c["nome"]) in so]
    arq, sit = DADOS / "noticias.json", DADOS / "situacao.json"
    antigas = json.loads(arq.read_text()) if arq.exists() else []
    situ = json.loads(sit.read_text()) if sit.exists() else {}
    conhecidas = {n["url"]: n for n in antigas}
    with ThreadPoolExecutor(60) as p:
        res = list(p.map(lambda c: varre(c, conhecidas, a.dias), alvo))
    for c, itens, via, motivo in res:
        k = f'{c["uf"]}/{c["nome"]}'
        for i in itens:
            i["visto"] = conhecidas.get(i["url"], {}).get("visto") or AGORA.isoformat(timespec="minutes")
            conhecidas[i["url"]] = i
        situ[k] = {"lida": AGORA.isoformat(timespec="minutes"), "itens": len(itens), "via": via, "motivo": motivo,
                   "ultima": itens[0]["data"] if itens else situ.get(k, {}).get("ultima")}
        print(f'{"ok  " if itens else "VAZIO"} {k:<32} {len(itens):>3}  {via or ""}  {motivo or ""}')
    validas = {(c["uf"], c["nome"]) for c in cidades}
    lim = (AGORA - timedelta(days=GUARDA_DIAS)).isoformat()
    novas = sorted((n for n in conhecidas.values() if n["data"] >= lim and (n["uf"], n["cidade"]) in validas), key=lambda n: n["data"], reverse=True)
    arq.write_text(json.dumps(novas, ensure_ascii=False, indent=1))
    sit.write_text(json.dumps(situ, ensure_ascii=False, indent=1))
    cheias = sum(1 for _, i, _, _ in res if i)
    print(f"\n{cheias} de {len(alvo)} cidades com notícia dos últimos {a.dias} dias · {len(novas)} notícias guardadas")
    return 0 if cheias >= len(alvo) * 0.4 or so else 1


if __name__ == "__main__":
    raise SystemExit(main())

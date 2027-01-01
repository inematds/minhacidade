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
ARQ_VISTOS = DADOS / "vistos.json"       # links sem data já vistos, por cidade
VISTOS = json.loads(ARQ_VISTOS.read_text()) if ARQ_VISTOS.exists() else {}
NOVOS_VISTOS = {}
ULTIMAS = {}             # data da notícia mais nova vista em cada cidade, mesmo fora da janela
MESES3 = {m[:3]: n for m, n in MESES.items()}

TEMAS = [
    ("Alerta e emergência", r"emerg[eê]ncia|temporal|temporais|alagamento|enchente|deslizamento|calamidade|estragos|defesa civil|cancelamento|falta de [aá]gua"),
    ("Saúde", r"sa[uú]de|vacina|ubs\b|upa\b|hospital|dengue|m[eé]dic|samu|consulta|exame"),
    ("Educação", r"escola|educa[cç]|matr[ií]cula|creche|aluno|professor|estudante|enem"),
    ("Trânsito e obras", r"tr[aâ]nsito|interdi|obra|pavimenta|asfalt|[oô]nibus|transporte|ponte|avenida|drenagem|viaduto|ciclovia"),
    ("Emprego e cursos", r"emprego|vaga|sine\b|concurso|processo seletivo|curso|capacita|est[aá]gio|empreended"),
    ("Cultura e turismo", r"cultura|festival|show|r[eé]veillon|carnaval|turis|museu|teatro|m[uú]sica|exposi|(?<!-)\bfeiras?\b|praia"),
    ("Impostos e serviços", r"iptu|imposto|tribut|taxa|boleto|nota fiscal|refis|d[ií]vida|expediente|atendimento|hor[aá]rio|funcionamento|coleta de lixo|abre e fecha"),
    ("Assistência", r"assist[eê]ncia social|cras\b|bolsa fam|cadastro [uú]nico|cad[uú]nico|minha casa|moradia|acolhi|idoso|mulher"),
    ("Meio ambiente", r"ambient|reciclag|[aá]rvore|parque|defesa civil|chuva|temporal|animal|castra"),
    ("Esporte", r"esport|corrida|futebol|campeonato|atleta|gin[aá]sio"),
]
# Notícia em que a pessoa pode ou precisa fazer algo.
ACAO = re.compile(
    r"inscri[cç][aã]o|inscri[cç][oõ]es|inscrev|matr[ií]cula|rematr|vacina[cç]|prazo|at[eé] (o )?dia|[uú]ltim[oa]s? dias?|"
    r"concurso|processo seletivo|vagas|iptu|refis|interdi|desvio|expediente|funcionamento|hor[aá]rio|ponto facultativo|"
    r"abertas?|agendamento|cadastr|plant[aã]o|coleta de lixo|abre e fecha|segunda via|recesso|desconto|saiba como|orienta|cancelamento|funcionar[aã]o|n[aã]o haver[aá]|proibi|convoca|situa[cç][aã]o de emerg", re.I)
# Serviço do governo para ele mesmo: não é notícia para o morador.
RUIDO = re.compile(
    r"^(ir para|pular para|diário oficial|extrato|edital de convoca|aviso de licita|preg[aã]o|portaria|decreto n|dispensa de|chamamento p|nota de (esclarecimento|pesar)|"
    r"arquivos para download|leia mais|saiba mais|ver mais|veja mais|todas as not|mais not|not[ií]cias?$|acess|cookies|pol[ií]tica de|termos de|mapa do site|"
    r"portal da transpar|carta de servi|ouvidoria)", re.I)


def limpa(t):
    t = html.unescape(html.unescape(t or ""))
    if "<" in t:
        t = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", t, flags=re.I)
        t = re.sub(r"<[^>]+>", " ", t)
    if "Ã" in t:                 # texto codificado duas vezes na origem
        for enc in ("cp1252", "latin-1"):
            try:
                t = t.encode(enc).decode("utf-8")
                break
            except UnicodeError:
                pass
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
    try:                        # há site que declara latin-1 e entrega utf-8
        txt = bruto.decode("utf-8")
    except UnicodeDecodeError:
        try:
            txt = bruto.decode(m[1].decode().lower() if m else "latin-1", "replace")
        except LookupError:
            txt = bruto.decode("latin-1")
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
        if re.search(r"\.(pdf|jpe?g|png|webp|docx?|xlsx?|zip|mp4)$", p.path, re.I) or re.search(r"/(tag|category|categoria|author|page|login|servicos?|pagina|transparencia|esic)/", p.path) or "e-page" in p.query:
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


GENERICAS = set("prefeitura municipal municipio portal oficial site pagina agencia imprensa noticias noticia de da do das dos e a o".split())


def generico(t, cidade):
    """'Portal da Prefeitura de Belo Horizonte' é o nome do site, não o título da notícia."""
    return not (set(re.findall(r"[a-z]+", sem_acento(t))) - GENERICAS - set(re.findall(r"[a-z]+", sem_acento(cidade))))


def data_do_corpo(d, corpo, titulo):
    """Data da notícia no texto da página. Cuidado: muitos sites mostram a data de HOJE no topo.
    Ordem: elemento de publicação, rótulo 'Publicado em', data com hora, qualquer outra. Data de hoje sem hora não vale."""
    def serve(x, com_hora):
        return x and (com_hora or x.date() != AGORA.date())

    for e in d.xpath("//time[contains(@id,'ublica') or contains(@class,'ublica')] | //*[contains(@class,'ublica') or contains(@id,'ublica')]")[:12]:
        x = limpa((e.get("datetime") or "") + " " + e.text_content())
        q = data_de(x) if len(x) < 140 else None
        if serve(q, re.search(r"\d[:h]\d\d", x)):
            return q
    i = corpo.rfind(titulo[:40]) if titulo else -1
    perto = [corpo[max(0, i - 300):i + 1100]] if i >= 0 else []
    data = r"(?:\d{1,2}[/.]\d{1,2}[/.]20\d\d|\d{1,2}º? (?:de )?[a-zç]{3,9}\.?,? (?:de )?20\d\d)"
    for trecho in perto + [corpo]:
        m = re.search(r"(?:publicad[oa]|publica[cç][aã]o|postad[oa])\b.{0,45}?(" + data + r")", trecho, re.I)
        if m and data_de(m[1]):
            return data_de(m[1])
        m = re.search(data + r"(?: às)?\W{1,5}\d{1,2}[:h]\d\d", trecho, re.I)
        if m and data_de(m[0]):
            return data_de(m[0])
    for e in d.iter("time"):
        x = (e.get("datetime") or "") + " " + limpa(e.text_content())
        if serve(data_de(x), re.search(r"\d[:h]\d\d", x)):
            return data_de(x)
    for m in re.finditer(data, perto[0] if perto else corpo[:1200], re.I):
        if serve(data_de(m[0]), False):
            return data_de(m[0])
    return None


def le_artigo(site, url, rotulo="", cidade=""):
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
    for v in (meta.get("article:published_time"), ld and ld[1], meta.get("datepublished"), meta.get("dc.date")):
        quando = quando or data_de(v)
    opcoes = [limpa(h.text_content()) for h in d.iter("h1")] + [limpa(meta.get("og:title")), rotulo, limpa(d.findtext(".//title"))] + [limpa(h.text_content()) for h in d.iter("h2")][:3]
    titulo = next((o for o in opcoes if 18 <= len(o) <= 260 and not generico(o, cidade) and not RUIDO.search(o)), "")
    for s in d.xpath("//script|//style|//nav|//footer"):
        s.drop_tree()
    corpo = re.sub(r"\s+", " ", d.text_content())
    quando = quando or data_do_corpo(d, corpo, titulo)
    txt = limpa(meta.get("og:description") or meta.get("description"))
    paras = [limpa(p.text_content()) for p in d.iter("p")]
    paras = [p for p in paras if len(p) > 90 and not re.search(r"cookie|javascript|todos os direitos", p, re.I)]
    if paras and (len(txt) < 70 or sem_acento(txt)[:30] == sem_acento(titulo)[:30] or re.search(r"site oficial|portal (oficial )?d[ae]|prefeitura municipal de [\w ]+$", txt, re.I)):
        txt = paras[0]
    return {"titulo": titulo, "url": u.split("#")[0], "resumo": txt, "reserva": paras[0] if paras else "", "data": quando}


def le_embutida(doc, base):
    """Site que traz a lista de notícias em JSON dentro da própria página (atributo data-page)."""
    for e in doc.xpath("//*[@data-page]"):
        try:
            lista = json.loads(e.get("data-page"))["props"]["noticias"]
        except (ValueError, KeyError, TypeError):
            continue
        lista = lista.get("data", []) if isinstance(lista, dict) else lista
        return [{"titulo": limpa(n.get("title")), "url": urljoin(base, n["link"]), "resumo": n.get("excerpt") or "", "data": data_de(n.get("date"))}
                for n in lista if isinstance(n, dict) and n.get("link") and n.get("title")]
    return []


def varre(c, conhecidas, dias):
    """Tenta, na ordem: fontes fixas da cidade, feed do site, lista de notícias.
    Sem nada na janela de dias, devolve as últimas de até GUARDA_DIAS."""
    fim = time.time() + c.get("teto", TETO_CIDADE)
    site, corte = Site(fim), AGORA - timedelta(days=dias)
    erros, melhor, via = [], [], None
    passadas, via_passadas = {}, None
    chave = f'{c["uf"]}/{c["nome"]}'

    def fresca(i):
        if not i["data"]:       # site sem data: vale o dia em que apareceu, se a cidade já foi lida antes
            novo = i["url"] not in VISTOS.get(chave, {})
            NOVOS_VISTOS.setdefault(chave, {})[i["url"]] = AGORA.date().isoformat()
            if novo and chave in VISTOS:
                i["data"], i["vista"] = AGORA, True
        return bool(i["data"]) and corte <= i["data"] <= AGORA + timedelta(hours=14)

    def tenta_feed(u):
        fu, b, _ = site.abre(u, c.get("teto", 10))
        return le_feed(b, fu) if re.search(rb"<(rss|feed|rdf)", b[:3000], re.I) else []

    def tenta_lista(u):
        fu, b, ct = site.abre(u)
        doc = arvore(b, ct)
        sai = le_embutida(doc, fu)
        if sai:
            return sai
        for url, rot in candidatos(doc, fu)[:MAX_ARTIGOS + 6]:
            if len(sai) >= MAX_ARTIGOS or time.time() > fim:
                break
            if RUIDO.search(rot or ""):
                continue
            if url in conhecidas:
                k = conhecidas[url]
                sai.append({**k, "data": data_de(k["data"])})
                continue
            try:
                sai.append(le_artigo(site, url, rot, c["nome"]))
            except Exception:
                pass
        return sai

    def usa(itens, rotulo):
        nonlocal melhor, via, via_passadas
        boas = [i for i in itens if fresca(i)]
        for i in itens:
            if i["data"] and i["data"] <= AGORA:
                ULTIMAS[chave] = max(ULTIMAS.get(chave, i["data"]), i["data"])
            if i["data"] and AGORA - timedelta(days=GUARDA_DIAS) <= i["data"] < corte:
                passadas[i["url"]] = i
                via_passadas = via_passadas or rotulo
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
    if not melhor and passadas:
        melhor, via = list(passadas.values())[:MAX_ARTIGOS], via_passadas
    sai, tit = [], set()
    vezes = {}
    for i in melhor:             # descrição igual em várias notícias é do site, não da notícia
        vezes[limpa(i["resumo"])] = vezes.get(limpa(i["resumo"]), 0) + 1
    for i in melhor:
        if vezes[limpa(i["resumo"])] > 1:
            i["resumo"] = i.get("reserva", "") if limpa(i.get("reserva", "")) != limpa(i["resumo"]) else ""
    for i in sorted(melhor, key=lambda i: i["data"], reverse=True):
        t = re.sub(r"\s*[|–-]\s*(Prefeitura|Portal|Munic[ií]pio)\b.*$", "", limpa(i["titulo"]))
        if t.isupper():
            t = t.capitalize()
        k = sem_acento(t)[:70]
        if len(t) < 18 or generico(t, c["nome"]) or RUIDO.search(t) or k in tit:
            continue
        tit.add(k)
        r = resumo(i["resumo"], t)
        tx = sem_acento(t + " " + r)
        # o título decide o tema; o resumo só entra quando o título não diz
        tema = next((n for n, p in TEMAS if re.search(p, t, re.I)), None) or next((n for n, p in TEMAS if re.search(p, r, re.I)), "Cidade")
        sai.append({"uf": c["uf"], "cidade": c["nome"], "titulo": t, "resumo": r, "url": i["url"],
                    "data": i["data"].isoformat(timespec="minutes"), "tema": tema,
                    "acao": bool(ACAO.search(t)), "origem": "site", **({"vista": True} if i.get("vista") else {})})
    motivo = None if sai else (erros[-1] if erros and not via else "site no ar, sem notícia com data nos últimos dias")
    if not sai and chave in ULTIMAS:
        motivo = f"a última notícia com data é de {ULTIMAS[chave]:%d/%m/%Y}"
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
        # segunda chance para site que só demorou
        lentas = [r[0] for r in res if not r[1] and "teto" not in r[0] and re.search(r"Timeout|timed out|HTTP Error 5", r[3] or "")]
        de_novo = {r[0]["nome"]: r for r in p.map(lambda c: varre(c, conhecidas, a.dias), lentas)}
        res = [de_novo.get(r[0]["nome"], r) if not r[1] else r for r in res]
    corte, cheias = AGORA - timedelta(days=a.dias), 0
    for c, itens, via, motivo in res:
        novas_n = sum(datetime.fromisoformat(i["data"]) >= corte for i in itens)
        cheias += bool(novas_n)
        if itens and not novas_n:
            motivo = f"nada nos últimos {a.dias} dias; {len(itens)} de até {GUARDA_DIAS} dias"
        k = f'{c["uf"]}/{c["nome"]}'
        for i in itens:
            i["visto"] = conhecidas.get(i["url"], {}).get("visto") or AGORA.isoformat(timespec="minutes")
            conhecidas[i["url"]] = i
        situ[k] = {"lida": AGORA.isoformat(timespec="minutes"), "itens": novas_n, "via": via, "motivo": motivo,
                   "ultima": itens[0]["data"] if itens else ULTIMAS[k].isoformat(timespec="minutes") if k in ULTIMAS else situ.get(k, {}).get("ultima")}
        print(f'{"ok   " if novas_n else "antes" if itens else "VAZIO"} {k:<32} {len(itens):>3}  {via or ""}  {motivo or ""}')
    validas = {(c["uf"], c["nome"]) for c in cidades}
    lim = (AGORA - timedelta(days=GUARDA_DIAS)).isoformat()
    novas = sorted((n for n in conhecidas.values() if n["data"] >= lim and (n["uf"], n["cidade"]) in validas), key=lambda n: n["data"], reverse=True)
    for k, v in NOVOS_VISTOS.items():
        VISTOS[k] = dict(list({**VISTOS.get(k, {}), **v}.items())[-200:])
    ARQ_VISTOS.write_text(json.dumps(VISTOS, ensure_ascii=False, indent=0))
    arq.write_text(json.dumps(novas, ensure_ascii=False, indent=1))
    sit.write_text(json.dumps(situ, ensure_ascii=False, indent=1))
    print(f"\n{cheias} de {len(alvo)} cidades com notícia dos últimos {a.dias} dias · {len(novas)} notícias guardadas")
    return 0 if cheias >= len(alvo) * 0.4 or so else 1


if __name__ == "__main__":
    raise SystemExit(main())

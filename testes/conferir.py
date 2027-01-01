#!/usr/bin/env python3
"""Trava antes de publicar: sai com 1 se algo não pode ir ao ar. uso: python3 testes/conferir.py"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from lxml import html

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "coleta"))
import coletar as c

falhas, AG = [], datetime.now(timezone.utc)
def ve(ok, msg):
    if not ok: falhas.append(msg)

# leitura de datas: o que já errou uma vez fica aqui
pag = lambda corpo: html.fromstring(f"<html><body>{corpo}</body></html>")
hoje = c.AGORA.strftime("%d/%m/%Y")
T = "Prefeitura abre matrícula da rede municipal"
def dc(corpo):
    d = pag(corpo); q = c.data_do_corpo(d, re.sub(r"\s+", " ", d.text_content()), T); return q and q.strftime("%d/%m/%Y")
ve(dc(f"<li>{hoje}</li><h1>{T}</h1><p>Turismo | 29/12/2026 - 10:59</p>") == "29/12/2026", "pegou a data do topo do site")
ve(dc(f"<li>{hoje}</li><h1>{T}</h1><p>texto</p>") is None, "aceitou a data de hoje do cabeçalho")
ve(dc(f"<h1>{T}</h1><em>Data de Publicação: quarta-feira, 30 de dezembro de 2026</em>") == "30/12/2026", "não leu data por extenso")
ve(c.generico("Portal da Prefeitura de Belo Horizonte", "Belo Horizonte") and not c.generico(T, "Belo Horizonte"), "título genérico")
ve(c.limpa("JordÃ£o") == "Jordão" and c.limpa("OPERAÇÃO VERÃO") == "OPERAÇÃO VERÃO", "acento quebrado")

cid = json.loads((R / "dados/cidades.json").read_text())
ve(len(cid) == 53 and sum(x["capital"] for x in cid) == 27, "a lista não tem 53 cidades com 27 capitais")
paginas = [p for p in R.rglob("index.html") if "correio" not in p.parts and "guia" not in p.parts]
ve(len(paginas) == 56, f"esperava 56 páginas, há {len(paginas)}")
com = 0
for p in paginas:
    d = html.fromstring(p.read_text())
    com += bool(d.xpath("//ul[@class='not']/li")) 
    for a in d.xpath("//a/@href | //link/@href | //script/@src"):
        if re.match(r"(https?:|tel:|#)", a): continue
        ve(not re.match(r"\w+:", a), f"link estranho em {p}: {a[:60]}")
        alvo = (p.parent / a.split("#")[0].split("?")[0]).resolve()
        ve((alvo / "index.html").exists() if alvo.is_dir() else alvo.exists(), f"link quebrado em {p.relative_to(R)}: {a}")
    ve(len(d.xpath("//h1")) == 1, f"h1 em {p}")
    ve(all(s.get("src") or "CIDADES" in s.text for s in d.xpath("//script")), f"script inesperado em {p}")
for n in json.loads((R / "dados/noticias.json").read_text()):
    q = datetime.fromisoformat(n["data"])
    ve(q <= AG + timedelta(hours=15), f'notícia no futuro: {n["cidade"]} {n["titulo"][:50]}')
    ve(not re.search("Ã[\u0080-\u00bf\u2010-\u203a]", n["titulo"]), f'acento quebrado: {n["titulo"][:60]}')
ve(com >= 20, f"só {com} cidades com notícia: a varredura falhou?")
t = json.loads((R / "dados/tempo.json").read_text())
ve(AG - datetime.fromisoformat(t["lido"]) < timedelta(hours=12), "previsão do tempo com mais de 12 horas")
print("\n".join(falhas[:30]) or f"OK: {len(paginas)} páginas, {com} cidades com notícia")
sys.exit(bool(falhas))

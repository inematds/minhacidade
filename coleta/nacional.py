#!/usr/bin/env python3
"""Notícias nacionais da Agência Brasil (EBC) para os destaques da capa. Guarda título, link e data.

uso: python3 coleta/nacional.py
"""
import json, re, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from lxml import etree

ARQ = Path(__file__).resolve().parent.parent / "dados" / "nacional.json"
FEED = "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"
HORAS = 72
FORA = {"esportes", "internacional"}     # só entram se forem graves
GRAVE = re.compile(
    r"trag[eé]dia|desastre|mortos\b|mortes\b|v[ií]timas|desaparecid|enchente|inunda[cç]|alagament|desliza|temporal|temporais|ciclone|"
    r"tornado|inc[eê]ndio|explos[aã]o|desaba|rompimento|queda de (avi[aã]o|aeronave|ponte|helic)|naufr[aá]gio|situa[cç][aã]o de emerg|calamidade|surto|epidemia|sem ([aá]gua|luz|energia)|apag[aã]o", re.I)
# Fora das emergências, só entra o que mexe com a vida de quase todo mundo. Sem nada assim, a lista fica curta.
SERVE = re.compile(
    r"benef[ií]cio|biometria|sal[aá]rio|\bINSS\b|aposentad|imposto|d[ií]vidas?\b|\bMEI\b|\bFGTS\b|\bPIS\b|\bpix\b|infla[cç]|juros|"
    r"pre[cç]os?\b|combust[ií]ve|conta de luz|tarifa|vacina|anvisa|elei[cç][aã]o|elei[cç][oõ]es|bolsa fam|\benem\b|feriado|volumes de chuva|onda de calor|frente fria", re.I)


def grave(titulo):
    return bool(GRAVE.search(titulo))


def serve(titulo):
    return bool(SERVE.search(titulo))


def le_feed(xml):
    sai = []
    for i in etree.fromstring(xml).iter("item"):
        t, u, q = (i.findtext("title") or "").strip(), (i.findtext("link") or "").strip(), i.findtext("pubDate")
        if not (t and u.startswith("https://agenciabrasil.ebc.com.br/") and q):
            continue
        secao = u.split(".br/", 1)[1].split("/")[0]
        if secao in FORA and not grave(t):
            continue
        sai.append({"titulo": t, "url": u, "data": parsedate_to_datetime(q).isoformat(), "secao": secao, "grave": grave(t)})
    return sai


def junta(velhas, novas, agora):
    por = {n["url"]: n for n in velhas + novas}
    corte = agora - timedelta(hours=HORAS)
    return sorted((n for n in por.values() if datetime.fromisoformat(n["data"]) >= corte),
                  key=lambda n: datetime.fromisoformat(n["data"]), reverse=True)


def main():
    req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0 (compatible; leitor-de-noticias/1.0)"})
    novas = le_feed(urllib.request.urlopen(req, timeout=30).read())
    velhas = json.loads(ARQ.read_text()) if ARQ.exists() else []
    todas = junta(velhas, novas, datetime.now(timezone.utc))
    ARQ.write_text(json.dumps(todas, ensure_ascii=False, indent=1))
    print(f'nacional: {len(novas)} lidas, {len(todas)} nas últimas {HORAS} h, {sum(n["grave"] for n in todas)} graves')


if __name__ == "__main__":
    main()

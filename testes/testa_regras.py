#!/usr/bin/env python3
"""Regras do filtro ético e dos destaques. uso: python3 testes/testa_regras.py"""
import sys
from datetime import datetime, timezone
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(R / "coleta"), str(R / "recebe")]
import filtro, juiz, nacional

a = filtro.avalia("O poste da minha rua está apagado há três semanas.")
assert a["estado"] == "fila" and not a["motivos"]
a = filtro.avalia("Buraco enorme na rua, me liga no (51) 99876-5432 ou joao@exemplo.com")
assert a["estado"] == "fila" and "99876" not in a["texto"] and "joao@" not in a["texto"]
a = filtro.avalia("Meu CPF é 123.456.789-09 e o carro ABC1D23 bloqueia a calçada todo dia")
assert "123.456" not in a["texto"] and "ABC1D23" not in a["texto"]
assert filtro.avalia("O secretário é um ladrão e todo mundo sabe disso")["estado"] == "retida"
r = filtro.avalia("Esse vizinho filho da puta joga lixo na rua")
assert r["estado"] == "recusada" and r["texto"] == ""
assert filtro.avalia("oi")["estado"] == "recusada"
assert filtro.avalia("Socorro, a casa está pegando fogo aqui na esquina")["emergencia"]

S = "x" * 32
assert filtro.anonimo("telegram", 1, S) == filtro.anonimo("telegram", 1, S) != filtro.anonimo("whatsapp", 1, S)
try:
    filtro.anonimo("telegram", 1, ""); raise SystemExit("aceitou segredo vazio")
except ValueError:
    pass

assert nacional.grave("Porto Alegre decreta situação de emergência após temporal")
assert not nacional.grave("Governo anuncia R$ 100 milhões para combate a queimadas no Pará")
assert nacional.grave("Parte de Porto Alegre pode passar virada do ano sem água e luz")
assert nacional.serve("Dívidas do MEI serão perdoadas automaticamente a partir desta sexta")
assert nacional.serve("Sul do país terá maiores volumes de chuva até 4 de janeiro")
for t in ("Corridas de rua marcam a virada do ano e inspiram metas para 2027", "Anac prorroga prazo para obras no Aeroporto de Fernando de Noronha"):
    assert not nacional.serve(t) and not nacional.grave(t), t
item = lambda s, t: f"<item><title>{t}</title><link>https://agenciabrasil.ebc.com.br/{s}/noticia/x-{len(t)}</link><pubDate>Thu, 31 Dec 2026 10:00:00 -0300</pubDate></item>"
ns = nacional.le_feed(f"<rss><channel>{item('esportes', 'Time vence a final')}{item('internacional', 'Terremoto deixa mortos no exterior')}{item('economia', 'Dívidas do MEI')}</channel></rss>".encode())
assert [n["secao"] for n in ns] == ["internacional", "economia"]
assert nacional.junta(ns, ns, datetime(2027, 1, 1, tzinfo=timezone.utc)).__len__() == 2
assert nacional.junta(ns, [], datetime(2027, 2, 1, tzinfo=timezone.utc)) == []
# segunda validação com juiz de mentira: o teste diário não gasta cota
MSG = "O poste da minha rua está apagado há três semanas."
sim, nao = (lambda t: {"decisao": "publicar", "motivo": "ok"}), (lambda t: {"decisao": "segurar", "motivo": "dúvida"})
def cai(t): raise TimeoutError
assert juiz.processa(MSG, sim)["estado"] == "aprovada"
assert juiz.processa(MSG, nao)["estado"] == juiz.processa(MSG, cai)["estado"] == "retida"
assert juiz.processa(MSG, lambda t: {"outra": 1})["estado"] == "retida"
assert juiz.processa(MSG, lambda t: {"decisao": "talvez", "motivo": ""})["estado"] == "retida"
assert juiz.processa("O secretário é um ladrão e todo mundo sabe disso", sim)["estado"] == "retida"
print("OK: filtro, segunda validação e destaques")

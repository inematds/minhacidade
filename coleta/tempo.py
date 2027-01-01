#!/usr/bin/env python3
"""Previsão (Open-Meteo) e avisos ativos (INMET) das cidades → dados/tempo.json.
Falhou? Mantém o arquivo anterior e sai com erro: a página mostra a hora da última leitura boa."""
import json, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "dados"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/140 Safari/537.36"}
AGORA = datetime.now(timezone(timedelta(hours=-3)))


def pega(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))


def previsao(cs):
    q = {"latitude": ",".join(str(c["lat"]) for c in cs), "longitude": ",".join(str(c["lon"]) for c in cs),
         "timezone": ",".join(c["fuso"] for c in cs), "forecast_days": 7,
         "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_gusts_10m_max,uv_index_max,sunrise,sunset",
         "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code"}
    return pega("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q, safe=",/"))


def periodos(h, dia):
    """Madrugada não entra: a edição sai de manhã."""
    sai = []
    for nome, a, b in (("manhã", 6, 12), ("tarde", 12, 18), ("noite", 18, 24)):
        ix = [i for i, t in enumerate(h["time"]) if t[:10] == dia and a <= int(t[11:13]) < b]
        sai.append({"nome": nome, "temp": round(max(h["temperature_2m"][i] for i in ix)),
                    "prob": max(h["precipitation_probability"][i] or 0 for i in ix),
                    "mm": round(sum(h["precipitation"][i] or 0 for i in ix), 1),
                    "cod": max(h["weather_code"][i] for i in ix)})
    return sai


def main():
    cs = json.loads((DADOS / "cidades.json").read_text())
    r = previsao(cs)
    assert len(r) == len(cs), "previsão incompleta"
    avisos, avisos_ok = {}, True
    try:
        d = pega("https://apiprevmet3.inmet.gov.br/avisos/ativos")
        for grupo in ("hoje", "futuro"):
            for av in d.get(grupo, []):
                for g in str(av["geocodes"]).split(","):
                    l = avisos.setdefault(g.strip(), [])
                    if all(x["id"] != av["id"] for x in l):
                        l.append({"id": av["id"], "o": av["descricao"], "sev": av["severidade"], "inicio": av["inicio"], "fim": av["fim"], "riscos": av["riscos"]})
    except Exception as e:
        avisos_ok = False
        print("INMET fora:", e)
    sai = {"lido": AGORA.isoformat(timespec="minutes"), "avisos_ok": avisos_ok, "cidades": {}}
    for c, p in zip(cs, r):
        dd = p["daily"]
        dias = [{"dia": dd["time"][i], "cod": dd["weather_code"][i], "max": round(dd["temperature_2m_max"][i]), "min": round(dd["temperature_2m_min"][i]),
                 "mm": round(dd["precipitation_sum"][i] or 0, 1), "prob": dd["precipitation_probability_max"][i] or 0,
                 "vento": round(dd["wind_gusts_10m_max"][i] or 0), "uv": round(dd["uv_index_max"][i] or 0),
                 "sol": [dd["sunrise"][i][11:], dd["sunset"][i][11:]]} for i in range(len(dd["time"]))]
        sai["cidades"][c["ibge"]] = {"dias": dias, "periodos": periodos(p["hourly"], dias[0]["dia"]), "avisos": avisos.get(c["ibge"], [])}
    (DADOS / "tempo.json").write_text(json.dumps(sai, ensure_ascii=False))
    print(f'tempo: {len(sai["cidades"])} cidades · {sum(1 for x in sai["cidades"].values() if x["avisos"])} com aviso do INMET')


if __name__ == "__main__":
    main()

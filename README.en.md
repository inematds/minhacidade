# minhacidade

[![minhacidade: a prefeitura avisou, você ficou sabendo?](guia/assets/banner-en.jpg)](https://inematds.github.io/minhacidade/guia/en/)

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

## What it is

minhacidade is a free website for anyone who wants to know what's going on in their own city without digging through the city hall website. Every morning it reads the official news and sorts it into three places: the front page, which is short and has what matters to the whole country; your city's page, with notices and the weather forecast; and the phone numbers and channels for filing complaints. It's a pilot with 53 cities. All you need to use it is a browser.

**Open the site:** https://minhacidade.inema.club/

## 📖 User guide

How to find your city, what each page shows and a complaint template you can copy: **https://inematds.github.io/minhacidade/guia/en/**

## How much it costs

Nothing. There is no sign-up, no paid plan and no program to install. The news doesn't go through AI, so there's also no quota or usage-based charge.

## In the works

Nothing on this list works today: messages from residents via Telegram or WhatsApp, community news, Civil Defense alerts from each municipality (today only INMET) and searching complaint websites. Details in `PLANO.md`.

## The three views

| View | Status |
|---|---|
| Roadmap | the [guide](https://inematds.github.io/minhacidade/guia/en/) |
| Playbook | missing: there is no manual for building it from scratch yet |
| Kit | this repository, with the reader, the site generator and the tests |

---

# Technical section

Pilot with 53 cities: the 27 capitals and one tourist city from each state (the Federal District only has Brasília). The list is in `dados/cidades.json`.

## The process, from start to finish

1. ⚙️ **Scan the city halls** — `python3 coleta/coletar.py`. Opens each city's official website (the feed, if there is one; otherwise the news list), respects `robots.txt` and saves title, excerpt, date and link in `dados/noticias.json`. Without a reliable date, the news item doesn't get in; on a site that never shows the date, the day the item appeared counts, from the second reading onward.
2. ⚙️ **Read the weather** — `python3 coleta/tempo.py`. 7-day forecast (Open-Meteo) and severe weather warnings (INMET) in `dados/tempo.json`.
3. ⚙️ **Read the country** — `python3 coleta/nacional.py`. Agência Brasil feed in `dados/nacional.json`; "serious" is decided by words in the title. Then `python3 gerar.py` builds the short front page with the map, the list of cities, one page and one RSS feed per city, "How it works" and "For city halls".
4. ⚙️ **Check** — `python3 testes/conferir.py`. Links, dates, titles and minimum number of cities. If it fails, nothing is published.
5. ⚙️ **Publish** — `./rodar.sh` tests the rules (`testes/testa_regras.py`), runs steps 1 to 4 and does commit and push; GitHub Pages puts it online. Dry run: `./rodar.sh --sem-publicar`.
6. 🧠 **Change a city or source** — edit `dados/cidades.json`. The `fontes` field points to the news page when the reader can't find it on its own.

The news doesn't go through AI: nothing is rewritten, so no quota is spent and there's no risk of AI changing what the city hall said. The only AI is the second validation of citizen messages (`recebe/juiz.py`, Claude via subscription), which only approves or holds, and isn't connected to any channel yet.

## Known limitations

- About 20 of the 53 cities don't have any news read yet: the site is JavaScript-only, offline, has no dates or forbids bots. Their page shows the weather and says so. The reason for each one is in `dados/situacao.json`.
- The news is the city hall's version. We don't copy photos or the full text.
- "Needs your attention" is chosen by words in the title and can be wrong.
- News submission by city halls via email: planned, not live.
- Citizen messages: rules and anonymity in `recebe/filtro.py`, second validation in `recebe/juiz.py`. No channel is connected. Plan in `PLANO.md`.
- "Urgent" on the front page is chosen by words in the title and can be wrong.

## Requirements

Python 3.12 with `lxml`. State outlines and coordinates: `giuliano-macedo/geodata-br-states` and `kelvins/municipios-brasileiros`.

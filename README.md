# minhacidade

[![minhacidade: a prefeitura avisou, você ficou sabendo?](guia/assets/banner.jpg)](https://inematds.github.io/minhacidade/guia/)

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

## O que é

O minhacidade é um site gratuito para quem quer saber o que acontece na própria cidade sem garimpar no site da prefeitura. Toda manhã ele lê as notícias oficiais e separa em três lugares: a capa, curta, com o que interessa ao país inteiro; a página da sua cidade, com os avisos e a previsão do tempo; e os telefones e canais para reclamar. É um piloto com 53 cidades. Para usar, basta um navegador.

**Abrir o site:** https://minhacidade.inema.club/

## 📖 Guia de uso

Como achar a sua cidade, o que cada página mostra e um modelo de reclamação para copiar: **https://inematds.github.io/minhacidade/guia/**

## Quanto custa

Nada. Não há cadastro, plano pago nem programa para instalar. As notícias não passam por IA, então também não há cota nem cobrança por uso.

## Em preparação

Nada desta lista funciona hoje: mensagem do morador por Telegram ou WhatsApp, notícias da comunidade, avisos da Defesa Civil de cada município (hoje só o INMET) e busca em sites de reclamação. Detalhes em `PLANO.md`.

## As três visões

| Visão | Situação |
|---|---|
| Roadmap | o [guia](https://inematds.github.io/minhacidade/guia/) |
| Playbook | falta: ainda não há o manual para montar do zero |
| Kit | este repositório, com o leitor, o gerador do site e os testes |

---

# Parte técnica

Piloto com 53 cidades: as 27 capitais e uma cidade turística de cada estado (o DF só tem Brasília). A lista está em `dados/cidades.json`.

## O processo, do início ao fim

1. ⚙️ **Varrer as prefeituras** — `python3 coleta/coletar.py`. Abre o site oficial de cada cidade (feed, se houver; senão a lista de notícias), respeita o `robots.txt` e guarda título, trecho, data e link em `dados/noticias.json`. Sem data confiável, a notícia não entra; em site que nunca mostra a data, vale o dia em que ela apareceu, da segunda leitura em diante. Cidade sem notícia nos últimos 7 dias mostra as últimas de até 30 dias, com esse aviso e fora de "Pede a sua atenção".
2. ⚙️ **Ler o tempo** — `python3 coleta/tempo.py`. Previsão de 7 dias (Open-Meteo) e avisos de tempo severo (INMET) em `dados/tempo.json`.
3. ⚙️ **Ler o país** — `python3 coleta/nacional.py`. Feed da Agência Brasil em `dados/nacional.json`; "grave" é decidido por palavras do título. Depois `python3 gerar.py` monta a capa curta com o mapa, a lista de cidades, uma página e um RSS por cidade, "Como funciona" e "Para prefeituras".
4. ⚙️ **Conferir** — `python3 testes/conferir.py`. Links, datas, títulos e número mínimo de cidades. Se falhar, nada é publicado.
5. ⚙️ **Publicar** — `./rodar.sh` testa as regras (`testes/testa_regras.py`), faz os passos 1 a 4 e dá commit e push; o GitHub Pages põe no ar. Ensaio: `./rodar.sh --sem-publicar`.
6. 🧠 **Trocar cidade ou fonte** — editar `dados/cidades.json`. O campo `fontes` aponta a página de notícias ou o feed quando o leitor não acha sozinho; `teto` dá mais segundos a um site muito lento.

As notícias não passam por IA: nada é reescrito, então não há gasto de cota nem risco de a IA mudar o que a prefeitura disse. A única IA é a segunda validação das mensagens do cidadão (`recebe/juiz.py`, Claude pela assinatura), que só aprova ou segura, e ainda não está ligada a canal nenhum.

## Limites conhecidos

- Cerca de 20 das 53 cidades ainda não têm notícia lida: site só com JavaScript, fora do ar, sem data ou que proíbe robô. A página delas mostra o tempo e diz isso. O motivo de cada uma fica em `dados/situacao.json`.
- A notícia é a versão da prefeitura. Não copiamos fotos nem o texto inteiro.
- "Pede a sua atenção" é escolhido por palavras do título e pode errar.
- Envio de notícia por e-mail da prefeitura: planejado, não está no ar.
- Mensagens do cidadão: regras e anonimato em `recebe/filtro.py`, segunda validação em `recebe/juiz.py`. Nenhum canal está ligado. Plano em `PLANO.md`.
- "Urgente" na capa é escolhido por palavras do título e pode errar.

## Precisa de

Python 3.12 com `lxml`. Contornos dos estados e coordenadas: `giuliano-macedo/geodata-br-states` e `kelvins/municipios-brasileiros`.

# minhacidade

O que a prefeitura da sua cidade avisou hoje, e o tempo que vai fazer, numa página só. Edição nova toda manhã.

**No ar:** https://inematds.github.io/minhacidade/ (depois: `minhacidade.inema.club`)

Piloto com 53 cidades: as 27 capitais e uma cidade turística de cada estado (o DF só tem Brasília). A lista está em `dados/cidades.json`.

## O processo, do início ao fim

1. ⚙️ **Varrer as prefeituras** — `python3 coleta/coletar.py`. Abre o site oficial de cada cidade (feed, se houver; senão a lista de notícias), respeita o `robots.txt` e guarda título, trecho, data e link em `dados/noticias.json`. Sem data confiável, a notícia não entra; em site que nunca mostra a data, vale o dia em que ela apareceu, da segunda leitura em diante.
2. ⚙️ **Ler o tempo** — `python3 coleta/tempo.py`. Previsão de 7 dias (Open-Meteo) e avisos de tempo severo (INMET) em `dados/tempo.json`.
3. ⚙️ **Montar as páginas** — `python3 gerar.py`. Capa com o mapa, uma página e um RSS por cidade, "Como funciona" e "Para prefeituras".
4. ⚙️ **Conferir** — `python3 testes/conferir.py`. Links, datas, títulos e número mínimo de cidades. Se falhar, nada é publicado.
5. ⚙️ **Publicar** — `./rodar.sh` faz os passos 1 a 4 e dá commit e push; o GitHub Pages põe no ar. Ensaio: `./rodar.sh --sem-publicar`.
6. 🧠 **Trocar cidade ou fonte** — editar `dados/cidades.json`. O campo `fontes` aponta a página de notícias quando o leitor não a acha sozinho.

Não usa IA: nada é reescrito, então não há gasto de cota nem risco de a IA mudar o que a prefeitura disse.

## Limites conhecidos

- Cerca de 20 das 53 cidades ainda não têm notícia lida: site só com JavaScript, fora do ar, sem data ou que proíbe robô. A página delas mostra o tempo e diz isso. O motivo de cada uma fica em `dados/situacao.json`.
- A notícia é a versão da prefeitura. Não copiamos fotos nem o texto inteiro.
- "Pede a sua atenção" é escolhido por palavras do título e pode errar.
- Envio de notícia por e-mail da prefeitura: planejado, não está no ar.

## Precisa de

Python 3.12 com `lxml`. Contornos dos estados e coordenadas: `giuliano-macedo/geodata-br-states` e `kelvins/municipios-brasileiros`.

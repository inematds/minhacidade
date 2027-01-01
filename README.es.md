# minhacidade

[![minhacidade: la alcaldía avisó, ¿te enteraste?](guia/assets/banner-es.jpg)](https://inematds.github.io/minhacidade/guia/es/)

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

## Qué es

minhacidade es un sitio gratuito para quien quiere saber qué pasa en su propia ciudad sin tener que rebuscar en el sitio de la alcaldía. Cada mañana lee las noticias oficiales y las separa en tres lugares: la portada, breve, con lo que le interesa a todo el país; la página de tu ciudad, con los avisos y el pronóstico del tiempo; y los teléfonos y canales para reclamar. Es un piloto con 53 ciudades. Para usarlo, basta con un navegador.

**Abrir el sitio:** https://minhacidade.inema.club/

## 📖 Guía de uso

Cómo encontrar tu ciudad, qué muestra cada página y un modelo de reclamo para copiar: **https://inematds.github.io/minhacidade/guia/es/**

## Cuánto cuesta

Nada. No hay registro, plan de pago ni programa que instalar. Las noticias no pasan por IA, así que tampoco hay cuota ni cobro por uso.

## En preparación

Nada de esta lista funciona hoy: mensajes de los vecinos por Telegram o WhatsApp, noticias de la comunidad, avisos de Defensa Civil de cada municipio (hoy solo los del INMET) y búsqueda en sitios de reclamos. Detalles en `PLANO.md`.

## Las tres visiones

| Visión | Estado |
|---|---|
| Roadmap | la [guía](https://inematds.github.io/minhacidade/guia/es/) |
| Playbook | falta: todavía no existe el manual para montarlo desde cero |
| Kit | este repositorio, con el lector, el generador del sitio y las pruebas |

---

# Parte técnica

Piloto con 53 ciudades: las 27 capitales y una ciudad turística de cada estado (el DF solo tiene Brasília). La lista está en `dados/cidades.json`.

## El proceso, de principio a fin

1. ⚙️ **Recorrer las alcaldías** — `python3 coleta/coletar.py`. Abre el sitio oficial de cada ciudad (el feed, si lo hay; si no, la lista de noticias), respeta el `robots.txt` y guarda título, fragmento, fecha y enlace en `dados/noticias.json`. Sin una fecha confiable, la noticia no entra; en los sitios que nunca muestran la fecha, vale el día en que apareció, a partir de la segunda lectura.
2. ⚙️ **Leer el tiempo** — `python3 coleta/tempo.py`. Pronóstico de 7 días (Open-Meteo) y avisos de tiempo severo (INMET) en `dados/tempo.json`.
3. ⚙️ **Leer el país** — `python3 coleta/nacional.py`. Feed de Agência Brasil en `dados/nacional.json`; lo "grave" se decide por palabras del título. Después, `python3 gerar.py` arma la portada breve con el mapa, la lista de ciudades, una página y un RSS por ciudad, "Cómo funciona" y "Para alcaldías".
4. ⚙️ **Verificar** — `python3 testes/conferir.py`. Enlaces, fechas, títulos y número mínimo de ciudades. Si falla, no se publica nada.
5. ⚙️ **Publicar** — `./rodar.sh` prueba las reglas (`testes/testa_regras.py`), ejecuta los pasos 1 a 4 y hace commit y push; GitHub Pages lo pone en línea. Ensayo: `./rodar.sh --sem-publicar`.
6. 🧠 **Cambiar de ciudad o de fuente** — editar `dados/cidades.json`. El campo `fontes` apunta a la página de noticias cuando el lector no la encuentra por sí solo.

Las noticias no pasan por IA: no se reescribe nada, así que no hay gasto de cuota ni riesgo de que la IA cambie lo que dijo la alcaldía. La única IA es la segunda validación de los mensajes ciudadanos (`recebe/juiz.py`, Claude mediante la suscripción), que solo aprueba o retiene, y todavía no está conectada a ningún canal.

## Límites conocidos

- Cerca de 20 de las 53 ciudades todavía no tienen noticias leídas: sitio solo con JavaScript, fuera de línea, sin fecha o que prohíbe robots. Su página muestra el tiempo y lo indica. El motivo de cada una queda en `dados/situacao.json`.
- La noticia es la versión de la alcaldía. No copiamos fotos ni el texto completo.
- "Pide tu atención" se elige por palabras del título y puede equivocarse.
- Envío de noticias por correo electrónico desde la alcaldía: planeado, no está en línea.
- Mensajes ciudadanos: reglas y anonimato en `recebe/filtro.py`, segunda validación en `recebe/juiz.py`. No hay ningún canal conectado. Plan en `PLANO.md`.
- "Urgente" en la portada se elige por palabras del título y puede equivocarse.

## Requisitos

Python 3.12 con `lxml`. Contornos de los estados y coordenadas: `giuliano-macedo/geodata-br-states` y `kelvins/municipios-brasileiros`.

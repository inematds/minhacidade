"""Entrada de mensagens do cidadão: remetente anônimo e filtro ético por regras.

Ainda NÃO está ligado a Telegram nem WhatsApp. Nada aqui publica: o melhor resultado possível é "fila",
que significa esperar a leitura de uma pessoa. Regra automática não reconhece nome nem acusação disfarçada.
"""
import hashlib, hmac, re

DADOS_PESSOAIS = [
    ("e-mail", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("CPF", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")),
    ("telefone", re.compile(r"(?:\+?55[\s.-]?)?(?:\(\d{2}\)|\b\d{2})?[\s.-]?\b9?\d{4}[\s.-]?\d{4}\b")),
    ("placa", re.compile(r"\b[A-Z]{3}-?\d[A-Z0-9]\d{2}\b", re.I)),
    ("link", re.compile(r"(?:https?://|www\.)\S+", re.I)),
]
RECUSA = re.compile(
    r"\b(vou (te |o |a )?(matar|pegar|quebrar)|merece morrer|tem que morrer|filh[oa] da put[oa]|fdp|arrombad[oa]|vagabund[oa]|desgra[cç]ad[oa]|"
    r"vot[ae] (em|no|na)|compre agora|promo[cç][aã]o imperd)\b", re.I)
ACUSACAO = re.compile(r"ladr[aã]o|ladra\b|roub|corrup|propina|desvi(ou|aram|ando)|fraud|golpist|bandid|traficant|estupr|agredi|pedofil", re.I)
EMERGENCIA = re.compile(r"socorro|pegando fogo|inc[eê]ndio|desabou|desabando|soterrad|afogando|ferid[oa]|acidente agora|arma\b", re.I)


def anonimo(canal, remetente, segredo):
    """Apelido estável do remetente. O número ou o usuário nunca é guardado; sem o segredo não se refaz."""
    if not segredo or len(segredo) < 32:
        raise ValueError("segredo ausente ou curto: use pelo menos 32 caracteres, fora do repositório")
    return hmac.new(segredo.encode(), f"{canal}:{remetente}".encode(), hashlib.sha256).hexdigest()[:16]


def avalia(texto):
    """Devolve {"estado": recusada|retida|fila, "texto": sem dados pessoais, "motivos": [...], "emergencia": bool}."""
    t = re.sub(r"\s+", " ", texto or "").strip()
    emergencia, motivos = bool(EMERGENCIA.search(t)), []
    for nome, r in DADOS_PESSOAIS:
        t, n = r.subn(f"[{nome} removido]", t)
        if n:
            motivos.append(f"tinha {nome}")
    if len(t) < 15 or len(t) > 1500:
        estado = "recusada"; motivos.append("curta ou longa demais")
    elif RECUSA.search(t):
        estado = "recusada"; motivos.append("ameaça, ofensa ou propaganda")
    elif ACUSACAO.search(t):
        estado = "retida"; motivos.append("acusa alguém: só sai com prova e revisão")
    else:
        estado = "fila"
    if estado == "recusada":
        t = ""                      # o que foi recusado não é guardado
    return {"estado": estado, "texto": t, "motivos": motivos, "emergencia": emergencia}

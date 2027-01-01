#!/usr/bin/env bash
# Edição da manhã: varre, lê o tempo, monta, confere e publica. Falhou a conferência → não publica e avisa.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
exec 9>/tmp/minhacidade.lock; flock -n 9 || { echo "já está rodando"; exit 0; }
falhou() { ~/projetos/wifi/scripts/avisa-v3.sh "🚨 minhacidade: a edição de hoje FALHOU na etapa: $1. A de ontem continua no ar." || true; exit 1; }
git pull -q --rebase --autostash origin main || falhou "atualizar o repositório"
timeout 300 python3 coleta/coletar.py || falhou "ler as prefeituras"
timeout 120 python3 coleta/tempo.py || { sleep 60; timeout 120 python3 coleta/tempo.py; } || falhou "previsão do tempo"
python3 testes/testa_regras.py || falhou "regras do filtro"
# a fonte nacional fora do ar não segura a edição das cidades
timeout 90 python3 coleta/nacional.py || echo "Agência Brasil não respondeu; a capa usa o que já tinha"
python3 gerar.py || falhou "montar as páginas"
python3 testes/conferir.py || falhou "conferência"
[ "${1:-}" = "--sem-publicar" ] && exit 0
git add -A -- . ':(exclude)guia'      # guia é publicado à parte; nunca sai pela metade na edição
git diff --cached --quiet || git -c user.name=inematds -c user.email=inematds@gmail.com commit -qm "Edição de $(date +%d/%m/%Y)"
git push -q origin main || falhou "publicar"
echo "publicado: $(git log --oneline -1)"

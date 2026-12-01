#!/bin/zsh
# Coleta diária automática: roda no máximo 1x/dia por recorte (regra do projeto).
# Escopo: Caixa SP, MegaLeilões SP, Soleon (todos os sites), Portal Zuk SP (desde 30/11/2026).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs
LOG="logs/coleta_diaria.log"

{
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') ==="
  .venv/bin/python -m captacao coletar --fonte caixa --uf SP
  .venv/bin/python -m captacao coletar --fonte megaleiloes --recorte SP
  .venv/bin/python -m captacao coletar --fonte soleon --recorte todos
  .venv/bin/python -m captacao coletar --fonte zuk --recorte SP
  echo "--- fim ---"
} >> "$LOG" 2>&1

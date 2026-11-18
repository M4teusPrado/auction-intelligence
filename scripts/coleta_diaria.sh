#!/bin/zsh
# Coleta diária automática: roda no máximo 1x/dia por recorte (regra do projeto).
# Mesmo escopo que já existia manualmente: Caixa SP, MegaLeilões SP, Soleon (todos os sites).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs
LOG="logs/coleta_diaria.log"

{
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') ==="
  .venv/bin/python -m captacao coletar --fonte caixa --uf SP
  .venv/bin/python -m captacao coletar --fonte megaleiloes --recorte SP
  .venv/bin/python -m captacao coletar --fonte soleon --recorte todos
  echo "--- fim ---"
} >> "$LOG" 2>&1

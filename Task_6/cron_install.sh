#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
PYTHON="$REPO_ROOT/.venv/bin/python"
SCRIPT="$SCRIPT_DIR/update_index.py"
LOG="$SCRIPT_DIR/update.log"

# Validate
if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python venv not found at $PYTHON"
    echo "       Run: python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

CRON_LINE="0 6 * * *  $PYTHON $SCRIPT >> $LOG 2>&1"
MARKER="# synth_flux_kb daily update"

# Remove any previous entry, then append the new one
( crontab -l 2>/dev/null | grep -v "$MARKER" ; echo "$MARKER" ; echo "$CRON_LINE" ) | crontab -

echo "Cron job installed. Current crontab:"
crontab -l | grep -A1 "$MARKER"
echo ""
echo "The index will be updated every day at 06:00 local time."
echo "Logs → $LOG"

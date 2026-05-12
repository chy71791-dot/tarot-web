#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$(which python3)"
LOG="$SCRIPT_DIR/stock_agent.log"

# Default: 9:00 AM on weekdays (Mon-Fri) — edit to your preferred time
CRON_SCHEDULE="${CRON_SCHEDULE:-0 9 * * 1-5}"

CRON_CMD="$CRON_SCHEDULE cd \"$SCRIPT_DIR\" && \"$PYTHON\" stock_agent.py >> \"$LOG\" 2>&1"

# Add to crontab (avoid duplicates)
(crontab -l 2>/dev/null | grep -v "stock_agent.py"; echo "$CRON_CMD") | crontab -

echo "✓ Cron job installed: runs at '$CRON_SCHEDULE'"
echo "  Log file: $LOG"
echo ""
echo "To change the schedule, edit crontab with: crontab -e"
echo "To run manually: cd $SCRIPT_DIR && python3 stock_agent.py"

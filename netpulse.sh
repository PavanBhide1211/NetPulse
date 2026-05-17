#!/usr/bin/env bash
# ---------------------------------------------------------------------------
#  NetPulse - one-click launcher (macOS / Linux)
#
#  Starts continuous monitoring. Press Ctrl+C in this window to stop.
#
#  Defaults: check every 60s; speed test every 15 cycles; logs to ./logs/
#  Override:  INTERVAL=30 SPEED_EVERY=30 ./netpulse.sh
# ---------------------------------------------------------------------------

set -euo pipefail

INTERVAL="${INTERVAL:-60}"
SPEED_EVERY="${SPEED_EVERY:-15}"
LOG_DIR="${LOG_DIR:-logs}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

mkdir -p "$LOG_DIR"
TODAY="$(date +%Y-%m-%d)"
LOG_FILE="$LOG_DIR/netpulse_${TODAY}.csv"

PY="python3"
command -v "$PY" >/dev/null 2>&1 || PY="python"

cat <<EOF

================================================================
  NetPulse
  Interval:     ${INTERVAL}s
  Speed test:   every ${SPEED_EVERY} cycle(s)
  Logging to:   ${LOG_FILE}
  Press Ctrl+C in this window to stop.
================================================================

EOF

exec "$PY" "$SCRIPT_DIR/netpulse.py" \
    --watch "$INTERVAL" \
    --speed-every "$SPEED_EVERY" \
    --append "$LOG_FILE"

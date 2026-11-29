#!/bin/bash
set -euo pipefail
umask 077
cd "$HOME/etf-saison-bot-60"
PY="$HOME/ai-trading-bot/.venv-v22/bin/python"
"$PY" -m py_compile eodhd_import_60.py eodhd_research_60.py eodhd_dashboard_60.py
"$PY" eodhd_research_60.py
mkdir -p "$HOME/.config/systemd/user"
for unit in etf60-research-dashboard.service etf60-research-import.service etf60-research-import.timer; do
  if test -e "$HOME/.config/systemd/user/$unit"; then
    echo "Existing unit $unit; refusing overwrite"
    exit 1
  fi
done
cat > "$HOME/.config/systemd/user/etf60-research-dashboard.service" <<'UNIT'
[Unit]
Description=ETF 6.0 private research dashboard
[Service]
WorkingDirectory=%h/etf-saison-bot-60
ExecStart=%h/ai-trading-bot/.venv-v22/bin/python -B eodhd_dashboard_60.py
Restart=on-failure
UMask=0077
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
cat > "$HOME/.config/systemd/user/etf60-research-import.service" <<'UNIT'
[Unit]
Description=ETF 6.0 research data refresh only
[Service]
Type=oneshot
WorkingDirectory=%h/etf-saison-bot-60
ExecStart=%h/ai-trading-bot/.venv-v22/bin/python -B eodhd_import_60.py --days 14
TimeoutStartSec=180
UMask=0077
NoNewPrivileges=true
UNIT
cat > "$HOME/.config/systemd/user/etf60-research-import.timer" <<'UNIT'
[Unit]
Description=ETF 6.0 next morning completed session research refresh
[Timer]
OnCalendar=Tue..Sat *-*-* 08:45:00 Europe/Berlin
Persistent=false
[Install]
WantedBy=timers.target
UNIT
systemd-analyze --user verify "$HOME/.config/systemd/user/etf60-research-dashboard.service" "$HOME/.config/systemd/user/etf60-research-import.service" "$HOME/.config/systemd/user/etf60-research-import.timer"
systemctl --user daemon-reload
systemctl --user enable --now etf60-research-dashboard.service
# Timer remains disabled until manual review; no automatic API requests here.
echo "DASHBOARD LOCAL 127.0.0.1:8783; IMPORT TIMER NOT ENABLED; NO ORDERS"

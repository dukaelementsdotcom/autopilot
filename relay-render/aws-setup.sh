#!/bin/bash
# One-time setup for the Research Machine's own relay/guard server (Ubuntu 24.04, AWS EC2 "User data" or run with sudo).
# Rebuilt Dec 8 2026 on the new account after the old server's account was lost.
# BEFORE PASTING: replace CHANGE_ME with a NEW long random password (letters and digits, no spaces),
# and put the SAME value in GitHub: autopilot -> Settings -> Secrets and variables -> Actions -> "RM_RELAY_KEY".
RELAY_KEY="CHANGE_ME"
REGION_LABEL="aws-stockholm"          # shown in health.json; match the region you launch in
REPO_REF="main"                       # branch or commit the code is taken from

set -e
if [ "$RELAY_KEY" = "CHANGE_ME" ] || [ ${#RELAY_KEY} -lt 24 ]; then echo "Set RELAY_KEY to a new random value of 24+ characters first"; exit 1; fi
export DEBIAN_FRONTEND=noninteractive
# 1 GB instances (t3.micro): add 2 GB swap so the recorder and workers don't run out of memory
if [ ! -f /swapfile ]; then fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile && echo '/swapfile none swap sw 0 0' >> /etc/fstab; fi
apt-get update -y
apt-get install -y curl unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades          # automatic security updates
apt-get install -y nodejs
if ! node -e 'process.exit(parseInt(process.versions.node) >= 18 ? 0 : 1)'; then
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && apt-get install -y nodejs
fi

mkdir -p /opt/relay && cd /opt/relay
for f in server.js live.js package.json; do
  curl -fsSL "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/${REPO_REF}/relay-render/$f" -o "$f"
done

# the key lives in a root-only file, not in the unit file
install -m 600 /dev/null /etc/relay.env
printf 'RELAY_KEY=%s\n' "$RELAY_KEY" > /etc/relay.env

cat > /etc/systemd/system/relay.service <<EOF
[Unit]
Description=Research Machine live relay
After=network-online.target
[Service]
WorkingDirectory=/opt/relay
EnvironmentFile=/etc/relay.env
Environment=PORT=8080
Environment=RELAY_REGION=${REGION_LABEL}
Environment=RELAY_WORKERS=2
ExecStart=/usr/bin/node /opt/relay/server.js
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
EOF

# Code updates are now MANUAL (no daily auto-pull of whatever is on main). To update, SSH in and run:
#   sudo /usr/local/bin/relay-update
cat > /usr/local/bin/relay-update <<EOF
#!/bin/bash
set -e
cd /opt/relay
for f in server.js live.js package.json; do
  curl -fsSL "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/${REPO_REF}/relay-render/\$f" -o "/tmp/\$f"
done
node --check /tmp/server.js
cp /tmp/server.js /tmp/live.js /tmp/package.json /opt/relay/
systemctl restart relay
echo "relay updated and restarted"
EOF
chmod +x /usr/local/bin/relay-update
rm -f /etc/cron.daily/relay-update

systemctl daemon-reload
systemctl enable --now relay

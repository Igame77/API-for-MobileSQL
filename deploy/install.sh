#!/usr/bin/env bash
# Run as root after uploading this project to /opt/mobilesql-api.
set -euo pipefail
cd /opt/mobilesql-api
if ! id mobilesql >/dev/null 2>&1; then
    useradd --system --home-dir /nonexistent --shell /usr/sbin/nologin mobilesql
fi
install -d -m 0750 -o root -g mobilesql /etc/mobilesql-api
python3 - <<'PY'
from pathlib import Path
import secrets
folder = Path('/etc/mobilesql-api')
api = folder / 'api.env'
mysql = folder / 'mysql.env'
if api.exists() != mysql.exists():
    raise SystemExit('Incomplete existing configuration; refusing to replace credentials')
if not api.exists():
    password = secrets.token_hex(24)
    mysql.write_text('MYSQL_ROOT_PASSWORD=' + secrets.token_hex(32) + '\nMYSQL_DATABASE=mobilesql\nMYSQL_USER=mobilesql\nMYSQL_PASSWORD=' + password + '\n')
    api.write_text('DATABASE_URL=mysql+aiomysql://mobilesql:' + password + '@127.0.0.1:13306/mobilesql?charset=utf8mb4\nAPI_KEY=' + secrets.token_urlsafe(48) + '\nDOCS_ENABLED=true\n')
    mysql.chmod(0o600)
    api.chmod(0o640)
PY
chown root:mobilesql /etc/mobilesql-api/api.env
if [ ! -f /etc/mobilesql-api/tls.key ]; then
    openssl req -x509 -newkey rsa:3072 -sha256 -days 365 -nodes \
        -keyout /etc/mobilesql-api/tls.key -out /etc/mobilesql-api/tls.crt \
        -subj '/CN=46.17.101.193' -addext 'subjectAltName=IP:46.17.101.193' 2>/dev/null
fi
chown root:mobilesql /etc/mobilesql-api/tls.key /etc/mobilesql-api/tls.crt
chmod 640 /etc/mobilesql-api/tls.key
chmod 644 /etc/mobilesql-api/tls.crt
python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python -m pip freeze > requirements.lock.txt
.venv/bin/python -m unittest discover -s tests -v
docker compose -p mobilesql -f deploy/compose.yaml up -d --wait --wait-timeout 240
set -a
source /etc/mobilesql-api/api.env
set +a
.venv/bin/python init_db.py
# Remove DDL and administrative privileges after explicit schema initialization.
docker exec mobilesql-db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -e "REVOKE ALL PRIVILEGES, GRANT OPTION FROM '\''mobilesql'\''@'\''%'\''; GRANT SELECT, INSERT, UPDATE, DELETE ON mobilesql.* TO '\''mobilesql'\''@'\''%'\'';"'
install -m 0644 deploy/mobilesql-api.service /etc/systemd/system/mobilesql-api.service
install -m 0644 deploy/mobilesql-backup.service /etc/systemd/system/mobilesql-backup.service
install -m 0644 deploy/mobilesql-backup.timer /etc/systemd/system/mobilesql-backup.timer
systemctl daemon-reload
systemctl enable --now mobilesql-backup.timer
systemctl enable --now mobilesql-api.service
sleep 2
systemctl is-active mobilesql-api.service
curl --retry 15 --retry-delay 2 --retry-connrefused --connect-timeout 5 --fail --silent --show-error --cacert /etc/mobilesql-api/tls.crt https://46.17.101.193:8088/health
printf '\nDeployment completed. Credentials: /etc/mobilesql-api/api.env (not printed).\n'

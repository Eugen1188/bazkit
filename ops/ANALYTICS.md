# Statistik mit Umami einrichten

Umami läuft als eigener Container neben bazkit, setzt keine Cookies und
speichert keine vollständigen IP-Adressen. Die Oberfläche ist unter
`https://stats.bazkit.de` erreichbar. Solange `BAZKIT_ANALYTICS_ENABLED` nicht
`True` ist, startet nichts davon.

Auf dem Server liefert der vorhandene nginx alle Websites aus
(`BAZKIT_PROXY_MODE=host`). Deshalb bekommt Umami dort einen eigenen,
zusätzlichen Eintrag. Die bestehenden Seiten werden nicht verändert.

## 1. DNS (IONOS, Domain bazkit.de → Reiter „DNS“)

Neuen Record anlegen: Typ `A`, Hostname `stats`, Wert `178.104.47.231`.

## 2. nginx und Zertifikat (auf dem Server)

```bash
cp -a /etc/nginx /root/nginx-backup-$(date +%F-%H%M)
cat > /etc/nginx/sites-available/bazkit-stats <<'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name stats.bazkit.de;

    location / {
        proxy_pass http://127.0.0.1:3001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
ln -s /etc/nginx/sites-available/bazkit-stats /etc/nginx/sites-enabled/bazkit-stats
nginx -t
```

Nur wenn `nginx -t` „syntax is ok“ und „test is successful“ meldet:

```bash
systemctl reload nginx
certbot --nginx -d stats.bazkit.de
```

## 3. Zugangsdaten in die .env

```bash
cd /opt/bazkit && cp .env .env.backup-$(date +%F-%H%M)
set_env() { if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
set_env BAZKIT_ANALYTICS_ENABLED True
set_env UMAMI_DB_PASSWORD "$(openssl rand -hex 24)"
set_env UMAMI_APP_SECRET "$(openssl rand -hex 32)"
```

Danach einen Deploy auslösen (Push auf `main`). Er startet `umami-db` und `umami`.

## 4. Umami einrichten (sofort nach dem ersten Start)

1. `https://stats.bazkit.de` öffnen und mit `admin` / `umami` anmelden.
2. **Sofort das Passwort ändern** (Einstellungen → Profil). Bis dahin kann sich
   jeder mit den Standarddaten anmelden.
3. Website hinzufügen: Name `bazkit`, Domain `bazkit.de`.
4. Die angezeigte **Website-ID** kopieren.

## 5. Zählen einschalten

```bash
cd /opt/bazkit
set_env() { if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
set_env ANALYTICS_SCRIPT_URL https://stats.bazkit.de/script.js
set_env ANALYTICS_WEBSITE_ID <Website-ID aus Schritt 4>
docker compose up -d --force-recreate backend
```

Das Frontend fragt die Werte über `/api/public-config/` ab und lädt das
Skript dann selbst. Leert man die beiden Werte wieder, wird nichts mehr gezählt.

## Rückweg

```bash
rm /etc/nginx/sites-enabled/bazkit-stats && systemctl reload nginx
cd /opt/bazkit && sed -i 's/^BAZKIT_ANALYTICS_ENABLED=.*/BAZKIT_ANALYTICS_ENABLED=False/' .env
docker compose --profile analytics stop umami umami-db
```

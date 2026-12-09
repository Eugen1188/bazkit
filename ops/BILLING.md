# Bezahlung mit RevenueCat + Stripe einrichten

Solange die Werte unten nicht in der Server-`.env` stehen, zeigt bazkit nur
„Premium kann in Kürze hier abgeschlossen werden“. Es wird nichts verkauft.

Geheime Werte (Secret Key, Webhook-Secret) **nie** in den Chat, in GitHub oder
in Screenshots, nur in `/opt/bazkit/.env` auf dem Server.

## 1. Stripe verbinden (einmalig, als Projekt-Eigentümer)

1. Stripe-Konto anlegen und verifizieren (Gewerbe, Bankkonto, Ausweis).
2. Stripe: **Stripe Tax nicht aktivieren** (Kleinunternehmer, § 19 UStG).
3. RevenueCat → **Web** → **RevenueCat Billing** → **Connect Stripe**.

## 2. Web-Billing-App und Produkte in RevenueCat

1. RevenueCat → **Web** → Web-Config anlegen (Name `bazkit Web`,
   Support-E-Mail `kontakt@ferchow-eugen.de`, Standardwährung EUR).
2. Produkte anlegen:
   - `bazkit_premium_monthly` – Abo, 1 Monat, 2,99 €
   - `bazkit_premium_yearly` – Abo, 1 Jahr, 24,99 €
   - Keine Testphase, kein Einführungspreis (sonst Texte in der App anpassen).
3. Beide Produkte dem Entitlement **`bazkit_premium`** zuordnen.
4. Offering **default** (als „Current“ markiert) mit zwei Paketen:
   - Paket-Typ **Monthly** → `bazkit_premium_monthly`
   - Paket-Typ **Annual** → `bazkit_premium_yearly`

   bazkit sucht genau diese beiden Paket-Typen.

## 3. Schlüssel und Webhook

1. **Öffentlicher Key:** RevenueCat → API keys → Key der Web-Billing-App
   (für Tests den Sandbox-Key, später den Produktions-Key).
2. **Geheimer Key:** RevenueCat → API keys → **+ New secret API key**, Version
   **v2**, Rechte:
   - `customer_information:customers:read`
   - `customer_information:subscriptions:read_write`
3. **Projekt-ID:** steht in der Browser-Adresse des Dashboards (`proj…`).
4. **Webhook-Secret** auf dem Server erzeugen:
   ```bash
   openssl rand -hex 32
   ```
5. RevenueCat → **Integrations → Webhooks → Add**:
   - URL: `https://bazkit.de/api/billing/revenuecat/webhook/`
   - Authorization header: `Bearer <Wert aus Schritt 4>`
   - Environment: beide (Sandbox und Production)

## 4. Server-`.env`

```bash
REVENUECAT_WEB_API_KEY=<öffentlicher Key>
REVENUECAT_SECRET_API_KEY=<geheimer v2-Key>
REVENUECAT_PROJECT_ID=<proj…>
REVENUECAT_WEBHOOK_AUTH=<Wert aus openssl, ohne "Bearer">
REVENUECAT_ENTITLEMENT=bazkit_premium
REVENUECAT_ACCEPT_SANDBOX=True      # nur während der Testphase
```

Danach das letzte Deployment in GitHub Actions erneut ausführen ("Re-run all
jobs"). **Nicht** `docker compose up --force-recreate backend` von Hand: Der
OpenAI-Schlüssel steht nicht in der `.env`, sondern kommt nur beim Deploy aus
den GitHub-Secrets; ein manueller Neustart würde ihn leeren.

## 5. Testkauf (Sandbox)

1. Auf bazkit.de einloggen → Einstellungen → **bazkit Premium**.
2. Abo wählen, Häkchen setzen, **Zahlungspflichtig abonnieren**.
3. Stripe-Testkarte `4242 4242 4242 4242`, beliebiges Datum in der Zukunft,
   beliebige Prüfziffer.
4. Danach muss „Dein Abo – Premium ist aktiv“ erscheinen.
5. Im Django-Admin unter **Abo-Ereignisse** taucht `INITIAL_PURCHASE` mit
   Ergebnis `synced:1` auf.
6. **Verträge hier kündigen** testen: Es kommt eine Bestätigungs-Mail, das Abo
   zeigt „gekündigt“.

## 6. Live schalten

1. In RevenueCat den Produktions-Key der Web-Billing-App verwenden.
2. `.env`: `REVENUECAT_WEB_API_KEY=<Produktions-Key>`,
   `REVENUECAT_ACCEPT_SANDBOX=False`, `PREMIUM_ENFORCEMENT_ENABLED=True`.
3. Deployment erneut ausführen (siehe oben).

Ab jetzt gelten die Grenzen des Basistarifs für alle ohne Abo. Einzelnen
Konten kann man im Django-Admin (Benutzereinstellungen → „premium active“)
Premium manuell schenken, z. B. Testern.

## Zurückrollen

`PREMIUM_ENFORCEMENT_ENABLED=False` setzen und das Deployment erneut ausführen. Dann
hat wieder jeder alles; laufende Abos bleiben in RevenueCat bestehen.

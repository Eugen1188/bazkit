# Bezahlung einrichten

bazkit verkauft Premium im Web über einen **eigenen Stripe-Checkout** (Karte,
PayPal, Apple Pay, Google Pay). RevenueCat ist für spätere Käufe in den
iOS-/Android-Apps gedacht; der RevenueCat-Teil weiter unten bleibt als
Alternative bestehen.

Geheime Werte (Schlüssel, Webhook-Secret) **nie** in den Chat, in GitHub oder
in Screenshots, nur in `/opt/bazkit/.env` auf dem Server.

Nach jeder Änderung an der `.env`: in GitHub unter Actions das letzte
"Deploy Bazkit" öffnen und **Re-run all jobs**. **Nicht** von Hand
`docker compose up --force-recreate backend` – der OpenAI-Schlüssel kommt nur
über das Deployment und würde fehlen.

## Stripe-Checkout (empfohlen)

Alles zuerst im **Testmodus** (Schalter „Testmodus“ bzw. Sandbox im
Stripe-Dashboard), später dasselbe noch einmal im Live-Modus.

1. **Produkte:** Produktkatalog → Produkt hinzufügen
   - „bazkit Premium (monatlich)“, wiederkehrend, monatlich, 2,99 EUR
   - „bazkit Premium (jährlich)“, wiederkehrend, jährlich, 24,99 EUR
   - Steuerverhalten: keine Steuer (Kleinunternehmer).
   - Von beiden die **Preis-ID** (`price_…`) notieren.
2. **Zahlungsmethoden:** Einstellungen → Zahlungen → Zahlungsmethoden →
   **PayPal aktivieren** (PayPal-Konto verbinden, ggf. wiederkehrende Zahlungen
   freischalten lassen). Karten, Apple Pay, Google Pay sind meist schon an.
   SEPA-Lastschrift und Klarna vorerst **aus** lassen.
3. **Kundenportal:** Einstellungen → Billing → Kundenportal → aktivieren:
   Zahlungsmethode ändern, Rechnungen anzeigen, **Abos kündigen (zum Ende des
   Abrechnungszeitraums)**. Kein Wechsel zwischen Abos nötig.
4. **Eingeschränkter Schlüssel:** Entwickler → API-Schlüssel →
   „Eingeschränkten Schlüssel erstellen“, Name `bazkit-server`, Rechte
   **Schreiben** für: Checkout Sessions, Customers, Subscriptions,
   Customer portal; **Lesen** für: Prices, Products. Alles andere „Keine“.
5. **Webhook:** Entwickler → Webhooks → Endpunkt hinzufügen
   - URL: `https://bazkit.de/api/billing/stripe/webhook/`
   - Ereignisse: `checkout.session.completed`,
     `customer.subscription.created`, `customer.subscription.updated`,
     `customer.subscription.deleted`, `invoice.paid`,
     `invoice.payment_failed`
   - Danach das **Signing secret** (`whsec_…`) anzeigen lassen.
6. **`.env` auf dem Server:**
   ```
   STRIPE_SECRET_KEY=rk_test_…
   STRIPE_WEBHOOK_SECRET=whsec_…
   STRIPE_PRICE_MONTHLY=price_…
   STRIPE_PRICE_YEARLY=price_…
   ```
   Dann Deployment erneut ausführen.
7. **Testkauf:** Premium-Seite → Abo wählen → Häkchen → „Zahlungspflichtig
   abonnieren“ → Stripe-Checkout: Karte `4242 4242 4242 4242` oder PayPal
   (im Testmodus ohne echtes Geld). Danach „Dein Abo“ auf der Premium-Seite,
   „Zahlungsart & Abo verwalten“ öffnet das Stripe-Kundenportal.

**Live schalten:** Schritte 1–5 im Live-Modus wiederholen, die Live-Werte
(`rk_live_…`, neues `whsec_…`, neue `price_…`) in die `.env`, dazu
`PREMIUM_ENFORCEMENT_ENABLED=True`, dann Deployment erneut ausführen.
Ein Test-Schlüssel akzeptiert nur Test-Ereignisse, ein Live-Schlüssel nur
Live-Ereignisse – Testkäufe können echtes Premium also nie freischalten.

---

## Alternative: RevenueCat-Bezahlfenster (ohne PayPal)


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

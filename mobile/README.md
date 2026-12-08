# bazkit für iOS und Android

Die Apps sind eine Capacitor-Hülle um das Angular-Frontend. Sie enthalten
die gebauten Webdateien und sprechen mit der API auf `https://bazkit.de`
(siehe `frontend/src/app/config/api.config.ts`, `NATIVE_APP_SERVER_ORIGIN`).

| Was | Wert |
| --- | --- |
| App-ID (Bundle ID / Package Name) | `de.bazkit.app` |
| Capacitor | 9.1 (CLI braucht Node 24+) |
| Android | minSdk 26, targetSdk 37 |
| iOS | ab iOS 16, Swift Package Manager (kein CocoaPods) |

## Lokal bauen

```bash
# 1. Web-Version bauen
cd frontend && npm ci && npm run build

# 2. In die Apps kopieren
cd ../mobile && npm ci && npx cap sync

# 3. In Android Studio bzw. Xcode (nur auf dem Mac) öffnen
npx cap open android
npx cap open ios
```

Nach jeder Frontend-Änderung Schritt 1 und `npx cap sync` wiederholen.

## Automatischer Build-Check

`.github/workflows/mobile.yml` baut bei jedem Push auf einen Feature-Branch
eine unsignierte Android-Debug-APK (als Download im Actions-Lauf) und einen
iOS-Simulator-Build. Es wird nichts signiert oder veröffentlicht.

## Was vor der Veröffentlichung noch fehlt

1. **Konten**: Apple Developer Program (99 USD/Jahr) und Google Play Console
   (25 USD einmalig). Neue private Play-Konten brauchen vor dem Release einen
   geschlossenen Test mit mindestens 12 Testern über 14 Tage.
2. **Icons und Splash-Screen**: z. B. mit `@capacitor/assets` aus einem
   1024×1024-Logo erzeugen.
3. **Signierung**: Android-Upload-Key und iOS-Zertifikate als GitHub-Secrets
   hinterlegen, dann einen Release-Workflow ergänzen.
4. **Bezahlung im App**: Digitale Abos müssen in den Apps über Apples bzw.
   Googles In-App-Kauf laufen (z. B. mit RevenueCat). Stripe allein reicht
   dort nicht.
5. **Store-Angaben**: Datenschutzerklärung-URL, Datenschutz-Fragebögen
   (App Privacy / Data Safety), Screenshots. Die von Apple verlangte
   Konto-Löschung in der App ist bereits in den Einstellungen vorhanden.

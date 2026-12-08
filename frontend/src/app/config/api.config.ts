declare global {
  interface Window {
    __BAZKIT_API_ROOT__?: string;
    __BAZKIT_WEBSOCKET_ROOT__?: string;
    Capacitor?: {
      isNativePlatform?: () => boolean;
      getPlatform?: () => string;
    };
  }
}

/**
 * Server, mit dem die iOS- und Android-App spricht.
 * Die App lädt ihre Dateien lokal aus dem App-Paket (Origin z. B.
 * capacitor://localhost oder https://localhost), daher kann sie die API
 * nicht relativ zum eigenen Origin finden.
 */
export const NATIVE_APP_SERVER_ORIGIN = 'https://bazkit.de';

/**
 * Die native Capacitor-Hülle legt `window.Capacitor` an, bevor unser Code
 * läuft. Im normalen Browser fehlt das Objekt.
 */
export function isNativeApp(): boolean {
  try {
    return window.Capacitor?.isNativePlatform?.() === true;
  } catch {
    return false;
  }
}

const nativeApp = isNativeApp();

// Wichtig: Die Android-App läuft unter https://localhost. Ohne den
// nativeApp-Check würde sie sich fälschlich für eine lokale Entwicklung halten.
const isLocalDevelopment = !nativeApp && ['localhost', '127.0.0.1'].includes(
  window.location.hostname
);

function defaultApiRoot(): string {
  if (nativeApp) {
    return `${NATIVE_APP_SERVER_ORIGIN}/api`;
  }
  return isLocalDevelopment
    ? 'http://localhost:8000'
    : `${window.location.origin}/api`;
}

function defaultWebsocketRoot(): string {
  if (nativeApp) {
    return NATIVE_APP_SERVER_ORIGIN.replace(/^http/, 'ws');
  }
  const websocketProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return isLocalDevelopment
    ? `${websocketProtocol}//localhost:8000`
    : `${websocketProtocol}//${window.location.host}`;
}

export const API_ROOT = window.__BAZKIT_API_ROOT__ || defaultApiRoot();

export const WEBSOCKET_ROOT = window.__BAZKIT_WEBSOCKET_ROOT__ || defaultWebsocketRoot();


export function apiEndpoint(path = ''): string {
  const normalizedPath = path.replace(/^\/+/, '');
  return normalizedPath ? `${API_ROOT}/${normalizedPath}` : API_ROOT;
}

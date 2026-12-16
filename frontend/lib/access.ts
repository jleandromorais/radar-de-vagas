// Senha de acesso ao JobPilot publicado. Fica só neste navegador (localStorage).
// No uso local o back-end não pede senha, então nada disso aparece.

const STORAGE_KEY = "jobpilot:access-key";
export const ACCESS_HEADER = "X-Access-Key";
export const LOGIN_PATH = "/entrar";

export function getAccessKey(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(STORAGE_KEY);
}

export function saveAccessKey(key: string): void {
  window.localStorage.setItem(STORAGE_KEY, key);
}

export function clearAccessKey(): void {
  window.localStorage.removeItem(STORAGE_KEY);
}

/** Leva para a tela de senha, lembrando a página atual para voltar depois. */
export function redirectToLogin(): void {
  if (window.location.pathname === LOGIN_PATH) return;
  const next = window.location.pathname + window.location.search;
  // Recarga completa de propósito: chamado fora de componentes, e descarta o estado sem senha.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign(`${LOGIN_PATH}?next=${encodeURIComponent(next)}`);
}

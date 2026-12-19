import { useSyncExternalStore } from "react";

export interface Session { token: string; identifier: string; kind: "email" | "phone"; expires_at: number }
const KEY = "autosense.session";
const EVENT = "autosense-auth";

export function getSession(): Session | null {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Session | null;
    if (!s || !s.identifier || s.expires_at * 1000 <= Date.now()) return null;
    return s;
  } catch { return null; }
}
export function setSession(s: Session) { localStorage.setItem(KEY, JSON.stringify(s)); window.dispatchEvent(new Event(EVENT)); }
export function clearSession() { localStorage.removeItem(KEY); window.dispatchEvent(new Event(EVENT)); }

const subscribe = (cb: () => void) => { window.addEventListener(EVENT, cb); window.addEventListener("storage", cb); return () => { window.removeEventListener(EVENT, cb); window.removeEventListener("storage", cb); }; };
const snapshot = () => localStorage.getItem(KEY);

/** Re-renders when the user logs in or out (also across tabs). */
export function useSession(): Session | null {
  useSyncExternalStore(subscribe, snapshot);
  return getSession();
}

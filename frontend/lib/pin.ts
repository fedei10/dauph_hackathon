"use client";
/** The PIN is never stored: only a salted PBKDF2 hash is. */
import { useSyncExternalStore } from "react";
import type { Pin } from "./store";

const hex = (b: ArrayBuffer | Uint8Array) => [...new Uint8Array(b as ArrayBuffer)].map((x) => x.toString(16).padStart(2, "0")).join("");
async function digest(pin: string, salt: string) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(pin), "PBKDF2", false, ["deriveBits"]);
  return hex(
    await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(salt), iterations: 200_000 }, key, 256),
  );
}
export async function makePin(pin: string): Promise<Pin> {
  const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
  return { salt, hash: await digest(pin, salt) };
}
export async function checkPin(pin: string, saved: Pin) {
  return (await digest(pin, saved.salt)) === saved.hash;
}

// Five wrong tries lock the keypad for 30 seconds, then one minute, and so on. Survives a reload.
const TRIES = "fahm.tries";
type Tries = { n: number; until: number };
export function tries(): Tries {
  try {
    return JSON.parse(localStorage.getItem(TRIES) ?? "") as Tries;
  } catch {
    return { n: 0, until: 0 };
  }
}
export function failed(): Tries {
  const n = tries().n + 1;
  const t = { n, until: n % 5 === 0 ? Date.now() + 30_000 * (n / 5) : 0 };
  localStorage.setItem(TRIES, JSON.stringify(t));
  return t;
}
export function clearTries() {
  localStorage.removeItem(TRIES);
}

// The adult area stays open until the adult goes back to the child, or after 10 quiet minutes.
const OPEN = "fahm.adult";
const LIMIT = 10 * 60_000;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
export function unlock() {
  sessionStorage.setItem(OPEN, String(Date.now()));
  emit();
}
export function lock() {
  sessionStorage.removeItem(OPEN);
  emit();
}
export function touchAdult() {
  if (isOpen()) sessionStorage.setItem(OPEN, String(Date.now()));
}
const isOpen = () => Date.now() - Number(sessionStorage.getItem(OPEN) ?? 0) < LIMIT;
export function useAdultOpen() {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l);
      const t = setInterval(l, 5000);
      return () => {
        listeners.delete(l);
        clearInterval(t);
      };
    },
    isOpen,
    () => false,
  );
}

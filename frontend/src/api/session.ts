// Credentials live only in sessionStorage (D7): they disappear with the tab and on sign-out.
// The bundle never ships documents, HMACs or preconfigured institutional keys.
const CREDENTIAL_KEYS = {
  institution: "traza.institution-credential",
  merchant: "traza.merchant-credential",
} as const;

// Screen state kept by the base screens until each one is integrated with the API.
const SCREEN_KEYS = ["traza-identity-verified"] as const;

export type CredentialKind = keyof typeof CREDENTIAL_KEYS;

export function saveCredential(kind: CredentialKind, value: string): void {
  const credential = value.trim();
  if (credential) sessionStorage.setItem(CREDENTIAL_KEYS[kind], credential);
}

export function readCredential(kind: CredentialKind): string | null {
  return sessionStorage.getItem(CREDENTIAL_KEYS[kind]);
}

export function clearSession(): void {
  for (const key of [...Object.values(CREDENTIAL_KEYS), ...SCREEN_KEYS]) {
    sessionStorage.removeItem(key);
  }
}

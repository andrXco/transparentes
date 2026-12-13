// Hash navigation shared by every screen.
export type Page =
  | "home"
  | "request"
  | "received"
  | "passport"
  | "observatory"
  | "report"
  | "login"
  | "registry"
  | "review"
  | "delivery";

export const validPages: Page[] = [
  "home",
  "request",
  "received",
  "passport",
  "observatory",
  "report",
  "login",
  "registry",
  "review",
  "delivery",
];

export const pageFromHash = (): Page => {
  const hash = window.location.hash.replace("#/", "") as Page;
  return validPages.includes(hash) ? hash : "home";
};

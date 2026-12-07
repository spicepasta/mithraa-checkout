import type { StoreConfig } from "./types";

/** Re-skin the storefront from the merchant config (CSS custom properties). */
export function applyTheme(theme: StoreConfig["theme"]): void {
  const root = document.documentElement.style;
  root.setProperty("--blue-600", theme.accent);
  root.setProperty("--blue-700", theme.accent_hover);
  root.setProperty("--blue-50", theme.accent_soft);
  root.setProperty("--navy-900", theme.header_from);
  root.setProperty("--navy-800", theme.header_to);
}

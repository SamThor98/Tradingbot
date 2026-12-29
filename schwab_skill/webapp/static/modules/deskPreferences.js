const THEME_KEY = "tradingbot.ui.color_theme";
const DENSITY_KEY = "tradingbot.ui.density";

function stored(key, fallback) {
  try {
    return localStorage.getItem(key) || fallback;
  } catch {
    return fallback;
  }
}

function persist(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* ignore quota / private mode */
  }
}

function systemTheme() {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function applyDeskPreferences() {
  const themePref = stored(THEME_KEY, "system");
  const density = stored(DENSITY_KEY, "comfortable");
  const theme = themePref === "system" ? systemTheme() : themePref;
  document.body.dataset.colorTheme = theme;
  document.documentElement.dataset.colorTheme = theme;
  document.body.dataset.density = density === "compact" || density === "dense" ? "compact" : "comfortable";
  document.documentElement.style.colorScheme = theme === "dark" ? "dark" : "light";
}

export function setupDeskPreferences() {
  applyDeskPreferences();
  const themeSelect = document.getElementById("colorThemeSelect");
  const densitySelect = document.getElementById("densitySelect");
  if (themeSelect) {
    themeSelect.value = stored(THEME_KEY, "system");
    themeSelect.addEventListener("change", () => {
      persist(THEME_KEY, themeSelect.value);
      applyDeskPreferences();
    });
  }
  if (densitySelect) {
    densitySelect.value = stored(DENSITY_KEY, "comfortable") === "compact" ? "compact" : "comfortable";
    densitySelect.addEventListener("change", () => {
      persist(DENSITY_KEY, densitySelect.value);
      applyDeskPreferences();
    });
  }
  if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
      if (stored(THEME_KEY, "system") === "system") applyDeskPreferences();
    });
  }
}

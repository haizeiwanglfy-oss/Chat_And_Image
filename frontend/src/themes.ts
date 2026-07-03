export interface ThemeDefinition {
  id: string;
  name: string;
  preview: [string, string, string]; // bg, surface, accent swatches
  vars: Record<string, string>;
}

export const THEMES: ThemeDefinition[] = [
  {
    id: "midnight",
    name: "午夜蓝",
    preview: ["#0f1117", "#1a1d27", "#6c8cff"],
    vars: {
      "--bg": "#0f1117",
      "--surface": "#1a1d27",
      "--surface2": "#242836",
      "--border": "#2e3345",
      "--text": "#e8eaef",
      "--muted": "#8b92a8",
      "--accent": "#6c8cff",
      "--accent-hover": "#8aa4ff",
      "--on-accent": "#ffffff",
    },
  },
  {
    id: "snow",
    name: "雪白",
    preview: ["#f4f6fa", "#ffffff", "#2563eb"],
    vars: {
      "--bg": "#f4f6fa",
      "--surface": "#ffffff",
      "--surface2": "#eef1f6",
      "--border": "#d8dee9",
      "--text": "#1a1d2e",
      "--muted": "#647089",
      "--accent": "#2563eb",
      "--accent-hover": "#1d4ed8",
      "--on-accent": "#ffffff",
    },
  },
  {
    id: "forest",
    name: "森绿",
    preview: ["#0f1612", "#162019", "#34d399"],
    vars: {
      "--bg": "#0f1612",
      "--surface": "#162019",
      "--surface2": "#1e2b23",
      "--border": "#2a3d32",
      "--text": "#e5f0ea",
      "--muted": "#86a393",
      "--accent": "#34d399",
      "--accent-hover": "#6ee7b7",
      "--on-accent": "#052e16",
    },
  },
  {
    id: "sakura",
    name: "樱花",
    preview: ["#1a1218", "#241a22", "#f472b6"],
    vars: {
      "--bg": "#1a1218",
      "--surface": "#241a22",
      "--surface2": "#2f2230",
      "--border": "#453040",
      "--text": "#fce7f3",
      "--muted": "#c4a3b4",
      "--accent": "#f472b6",
      "--accent-hover": "#f9a8d4",
      "--on-accent": "#500724",
    },
  },
  {
    id: "ocean",
    name: "深海",
    preview: ["#0a1219", "#101c28", "#22d3ee"],
    vars: {
      "--bg": "#0a1219",
      "--surface": "#101c28",
      "--surface2": "#162636",
      "--border": "#243647",
      "--text": "#e0f2fe",
      "--muted": "#7da8c0",
      "--accent": "#22d3ee",
      "--accent-hover": "#67e8f9",
      "--on-accent": "#083344",
    },
  },
  {
    id: "amber",
    name: "琥珀",
    preview: ["#14100a", "#1e1810", "#f59e0b"],
    vars: {
      "--bg": "#14100a",
      "--surface": "#1e1810",
      "--surface2": "#2a2218",
      "--border": "#3d3224",
      "--text": "#fef3c7",
      "--muted": "#b8a078",
      "--accent": "#f59e0b",
      "--accent-hover": "#fbbf24",
      "--on-accent": "#451a03",
    },
  },
  {
    id: "lavender",
    name: "薰衣草",
    preview: ["#13111a", "#1c1926", "#a78bfa"],
    vars: {
      "--bg": "#13111a",
      "--surface": "#1c1926",
      "--surface2": "#262233",
      "--border": "#3a354d",
      "--text": "#ede9fe",
      "--muted": "#a59ac0",
      "--accent": "#a78bfa",
      "--accent-hover": "#c4b5fd",
      "--on-accent": "#2e1065",
    },
  },
  {
    id: "carbon",
    name: "碳黑",
    preview: ["#0a0a0a", "#141414", "#e5e5e5"],
    vars: {
      "--bg": "#0a0a0a",
      "--surface": "#141414",
      "--surface2": "#1f1f1f",
      "--border": "#2e2e2e",
      "--text": "#f5f5f5",
      "--muted": "#a3a3a3",
      "--accent": "#e5e5e5",
      "--accent-hover": "#ffffff",
      "--on-accent": "#0a0a0a",
    },
  },
];

export const DEFAULT_THEME_ID = "midnight";

export function getTheme(id: string): ThemeDefinition {
  return THEMES.find((t) => t.id === id) ?? THEMES[0];
}

export function applyTheme(id: string): void {
  const theme = getTheme(id);
  const root = document.documentElement;
  root.setAttribute("data-theme", theme.id);
  Object.entries(theme.vars).forEach(([key, value]) => {
    root.style.setProperty(key, value);
  });
}

export const THEME_STORAGE_KEY = "chat-and-image-theme";

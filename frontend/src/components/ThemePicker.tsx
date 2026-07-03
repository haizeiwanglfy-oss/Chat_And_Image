import { useEffect, useRef, useState } from "react";
import { useTheme } from "../ThemeContext";
import { THEMES } from "../themes";

export default function ThemePicker() {
  const { themeId, setThemeId } = useTheme();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="theme-picker" ref={rootRef}>
      <button
        type="button"
        className="theme-picker-trigger"
        onClick={() => setOpen((v) => !v)}
        title="界面配色"
        aria-label="界面配色"
        aria-expanded={open}
      >
        <span className="theme-picker-icon">🎨</span>
      </button>

      {open && (
        <div className="theme-picker-menu" role="menu">
          <div className="theme-picker-title">界面配色</div>
          <ul className="theme-picker-list">
            {THEMES.map((theme) => (
              <li key={theme.id}>
                <button
                  type="button"
                  role="menuitemradio"
                  aria-checked={themeId === theme.id}
                  className={`theme-picker-option ${themeId === theme.id ? "active" : ""}`}
                  onClick={() => {
                    setThemeId(theme.id);
                    setOpen(false);
                  }}
                >
                  <span className="theme-swatch">
                    <i style={{ background: theme.preview[0] }} />
                    <i style={{ background: theme.preview[1] }} />
                    <i style={{ background: theme.preview[2] }} />
                  </span>
                  <span className="theme-name">{theme.name}</span>
                  {themeId === theme.id && <span className="theme-check">✓</span>}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

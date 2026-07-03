import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ThemeProvider } from "./ThemeContext";
import App from "./App";
import { applyTheme, DEFAULT_THEME_ID, THEME_STORAGE_KEY } from "./themes";
import "./styles.css";

// Apply saved theme before first paint to avoid flash
applyTheme(localStorage.getItem(THEME_STORAGE_KEY) || DEFAULT_THEME_ID);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ThemeProvider>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ThemeProvider>
  </React.StrictMode>
);
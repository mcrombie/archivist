/**
 * Plain language: Start Archivist in the browser and give the page its initial
 * appearance before the reader begins a conversation.
 *
 * Technical role: Load global styles, set the default theme, and mount App into
 * the root DOM element using ReactDOM.createRoot and React.StrictMode.
 */
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./appearance/styles.css";
import "./conversation/conversation.css";
import { DEFAULT_THEME } from "./appearance/themes";

// Every visit opens in the default theme; paint it before React mounts to avoid a flash.
document.documentElement.dataset.vibe = DEFAULT_THEME;

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

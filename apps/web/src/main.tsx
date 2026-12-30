import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./auth";
import { createApi } from "./api";
import { ApiProvider } from "./api/context";
import { LangProvider } from "./i18n";
import "./styles.css";

const api = createApi(import.meta.env.VITE_API_MODE === "http" ? "http" : "mock");

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <LangProvider>
      <ApiProvider api={api}>
        <AuthProvider>
          <BrowserRouter>
            <App />
          </BrowserRouter>
        </AuthProvider>
      </ApiProvider>
    </LangProvider>
  </React.StrictMode>,
);

import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useLang } from "../i18n";

export function Shell() {
  const { t, toggle } = useLang();
  const { signOut } = useAuth();
  const navigate = useNavigate();
  return (
    <div className="shell">
      <header className="topbar">
        <strong>{t("appName")}</strong>
        <nav aria-label="main">
          <NavLink to="/inbox">{t("inbox")}</NavLink>
          <NavLink to="/channels">{t("channels")}</NavLink>
          <NavLink to="/funnel">{t("funnel")}</NavLink>
        </nav>
        <div className="actions">
          <button type="button" onClick={toggle}>
            {t("language")}
          </button>
          <button
            type="button"
            onClick={() => {
              signOut();
              navigate("/login");
            }}
          >
            {t("logout")}
          </button>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}

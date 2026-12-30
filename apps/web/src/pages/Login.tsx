import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useLang } from "../i18n";

export function Login() {
  const { t, toggle } = useLang();
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await signIn(email, password);
      navigate("/inbox");
    } catch {
      setError(t("invalidLogin"));
    }
  }

  return (
    <form className="login" onSubmit={submit}>
      <h1>{t("appName")}</h1>
      <label>
        {t("email")}
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
      </label>
      <label>
        {t("password")}
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
      </label>
      {error && <p role="alert">{error}</p>}
      <button type="submit">{t("login")}</button>
      <button type="button" className="link" onClick={toggle}>
        {t("language")}
      </button>
    </form>
  );
}

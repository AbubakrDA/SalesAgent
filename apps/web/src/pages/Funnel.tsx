import { useApi } from "../api/context";
import { useAuth } from "../auth";
import { formatMoney, useLang } from "../i18n";
import { useAsync } from "./useAsync";

export function Funnel() {
  const api = useApi();
  const { token } = useAuth();
  const { t, lang } = useLang();
  const { data, error, loading } = useAsync(() => api.getFunnel(token ?? ""), [api, token]);

  if (loading) return <p aria-busy="true">…</p>;
  if (error || !data) return <p role="alert">{error}</p>;

  const steps = [
    { label: t("chats"), value: data.chats },
    { label: t("sawProducts"), value: data.sawProducts },
    { label: t("clickedProduct"), value: data.clickedProduct },
    { label: t("orders"), value: data.orders },
  ];
  const nf = new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US");
  const conversion = data.chats > 0 ? data.orders / data.chats : 0;

  return (
    <section>
      <ol className="funnel">
        {steps.map((s) => (
          <li key={s.label}>
            <span>{s.label}</span>
            <div className="bar" style={{ inlineSize: `${data.chats > 0 ? (s.value / data.chats) * 100 : 0}%` }} />
            <strong>{nf.format(s.value)}</strong>
          </li>
        ))}
      </ol>
      <p>
        {t("revenue")}: <strong>{formatMoney(data.revenue, data.currency, lang)}</strong>
      </p>
      <p>
        {t("conversion")}:{" "}
        <strong>{new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US", { style: "percent", maximumFractionDigits: 1 }).format(conversion)}</strong>
      </p>
    </section>
  );
}

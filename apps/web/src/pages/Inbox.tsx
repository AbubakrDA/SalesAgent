import { useState } from "react";
import { useApi } from "../api/context";
import { useAuth } from "../auth";
import { ProductCard } from "../components/ProductCard";
import { useLang } from "../i18n";
import { useAsync } from "./useAsync";

export function Inbox() {
  const api = useApi();
  const { token } = useAuth();
  const { t } = useLang();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { data, error, loading } = useAsync(() => api.listConversations(token ?? ""), [api, token]);

  if (loading) return <p aria-busy="true">…</p>;
  if (error) return <p role="alert">{error}</p>;
  if (!data || data.length === 0) return <p>{t("noConversations")}</p>;
  const selected = data.find((c) => c.id === selectedId) ?? null;
  const statusLabel = { ai: t("aiHandling"), handoff: t("handoff"), closed: t("closed") } as const;

  return (
    <div className="inbox">
      <ul className="conversation-list" aria-label={t("inbox")}>
        {data.map((c) => (
          <li key={c.id}>
            <button type="button" aria-pressed={c.id === selectedId} onClick={() => setSelectedId(c.id)}>
              <strong>{c.customerName}</strong>
              <span className="meta">
                {c.channel} · {statusLabel[c.status]}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <section className="conversation" aria-live="polite">
        {selected ? (
          selected.messages.map((m) => (
            <div key={m.id} className={`bubble ${m.role}`}>
              {/* Rendered as plain text; React escapes it. Never use dangerouslySetInnerHTML. */}
              <p>{m.text}</p>
              {m.products?.map((p) => <ProductCard key={p.id} product={p} />)}
            </div>
          ))
        ) : (
          <p>{t("selectConversation")}</p>
        )}
      </section>
    </div>
  );
}

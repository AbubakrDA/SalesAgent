import { useRef, useState, type FormEvent } from "react";
import { isSafeHttpUrl, type ChatMessage, type Language, type Product } from "@salesagent/api-types";
import { money, strings } from "./i18n";
import type { ChatTransport } from "./transport";

function ProductCard({ product, lang }: { product: Product; lang: Language }) {
  return (
    <article className="sa-card" aria-label={product.name}>
      <h4>{product.name}</h4>
      <p className="sa-price">
        <strong>{money(product.price, product.currency, lang)}</strong>
        {product.compareAtPrice !== undefined && <s>{money(product.compareAtPrice, product.currency, lang)}</s>}
      </p>
      {product.variants && (
        <ul className="sa-variants">
          {product.variants.map((v) => (
            <li key={v.id}>{v.label}</li>
          ))}
        </ul>
      )}
      {isSafeHttpUrl(product.checkoutUrl) && (
        <a className="sa-button" href={product.checkoutUrl} target="_blank" rel="noopener noreferrer">
          {strings[lang].buy}
        </a>
      )}
    </article>
  );
}

export function Widget({ transport, lang = "en" }: { transport: ChatTransport; lang?: Language }) {
  const s = strings[lang];
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const counter = useRef(0);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const value = text.trim();
    if (!value || busy) return;
    setText("");
    setError(false);
    setBusy(true);
    const mine: ChatMessage = { id: `c${++counter.current}`, role: "customer", text: value, createdAt: new Date().toISOString() };
    setMessages((m) => [...m, mine]);
    try {
      const replies = await transport.send(value);
      setMessages((m) => [...m, ...replies]);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="sa-root" dir={lang === "ar" ? "rtl" : "ltr"} lang={lang}>
      {!open && (
        <button type="button" className="sa-launcher" aria-label={s.open} onClick={() => setOpen(true)}>
          💬
        </button>
      )}
      {open && (
        <section className="sa-panel" role="dialog" aria-label={s.title}>
          <header>
            <strong>{s.title}</strong>
            <button type="button" aria-label={s.close} onClick={() => setOpen(false)}>
              ✕
            </button>
          </header>
          {/* Messages are rendered as plain text (React escapes); never as HTML. */}
          <div className="sa-log" role="log" aria-live="polite">
            {messages.map((m) => (
              <div key={m.id} className={`sa-msg sa-${m.role}`}>
                <p>{m.text}</p>
                {m.products?.map((p) => <ProductCard key={p.id} product={p} lang={lang} />)}
              </div>
            ))}
            {error && <p role="alert">{s.error}</p>}
          </div>
          <form onSubmit={submit}>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder={s.placeholder} aria-label={s.placeholder} />
            <button type="submit" disabled={busy}>
              {s.send}
            </button>
          </form>
        </section>
      )}
    </div>
  );
}

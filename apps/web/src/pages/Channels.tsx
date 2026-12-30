import { useEffect, useState } from "react";
import type { ChannelSetting } from "@salesagent/api-types";
import { useApi } from "../api/context";
import { useAuth } from "../auth";
import { useLang } from "../i18n";

const labels: Record<string, string> = {
  web: "Website",
  whatsapp: "WhatsApp",
  instagram: "Instagram",
  messenger: "Messenger",
  email: "Email",
};

export function Channels() {
  const api = useApi();
  const { token } = useAuth();
  const { t } = useLang();
  const [items, setItems] = useState<ChannelSetting[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listChannels(token ?? "").then(setItems, (e: unknown) => setError(e instanceof Error ? e.message : "error"));
  }, [api, token]);

  async function toggle(item: ChannelSetting) {
    try {
      const updated = await api.setChannel(token ?? "", item.channel, !item.enabled);
      setItems((current) => current?.map((c) => (c.channel === updated.channel ? updated : c)) ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "error");
    }
  }

  if (error) return <p role="alert">{error}</p>;
  if (!items) return <p aria-busy="true">…</p>;
  return (
    <section>
      <p>{t("channelHelp")}</p>
      <ul className="channels">
        {items.map((item) => (
          <li key={item.channel}>
            <span>{labels[item.channel] ?? item.channel}</span>
            <button type="button" role="switch" aria-checked={item.enabled} aria-label={labels[item.channel]} onClick={() => toggle(item)}>
              {item.enabled ? t("enabled") : "—"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

import type { Language } from "@salesagent/api-types";

export const strings = {
  en: { open: "Open chat", close: "Close chat", title: "Chat with us", placeholder: "Type a message…", send: "Send", buy: "Buy Now", error: "Something went wrong. Please try again." },
  ar: { open: "افتح المحادثة", close: "أغلق المحادثة", title: "تحدث معنا", placeholder: "اكتب رسالة…", send: "إرسال", buy: "اشتري الآن", error: "حدث خطأ. حاول مرة أخرى." },
} as const;

export function money(amount: number, currency: string, lang: Language): string {
  return new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US", { style: "currency", currency }).format(amount);
}

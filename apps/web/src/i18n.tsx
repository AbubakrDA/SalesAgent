import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Language } from "@salesagent/api-types";

const dict = {
  en: {
    appName: "SalesAgent",
    login: "Sign in",
    email: "Email",
    password: "Password",
    logout: "Sign out",
    inbox: "Inbox",
    channels: "Channels",
    funnel: "Revenue funnel",
    noConversations: "No conversations yet",
    selectConversation: "Select a conversation",
    handoff: "Needs a human",
    aiHandling: "AI handling",
    closed: "Closed",
    chats: "Chats",
    sawProducts: "Saw products",
    clickedProduct: "Clicked a product",
    orders: "Orders credited to the agent",
    revenue: "Revenue",
    conversion: "Chat to order",
    channelHelp: "Choose which channels the agent answers on.",
    enabled: "Enabled",
    language: "العربية",
    invalidLogin: "Enter an email and a password",
  },
  ar: {
    appName: "سيلز إيجنت",
    login: "تسجيل الدخول",
    email: "البريد الإلكتروني",
    password: "كلمة المرور",
    logout: "تسجيل الخروج",
    inbox: "صندوق الوارد",
    channels: "القنوات",
    funnel: "قمع الإيرادات",
    noConversations: "لا توجد محادثات بعد",
    selectConversation: "اختر محادثة",
    handoff: "يحتاج موظف",
    aiHandling: "يتولاها الذكاء الاصطناعي",
    closed: "مغلقة",
    chats: "المحادثات",
    sawProducts: "شاهدوا المنتجات",
    clickedProduct: "ضغطوا على منتج",
    orders: "طلبات نُسبت للوكيل",
    revenue: "الإيرادات",
    conversion: "من المحادثة إلى الطلب",
    channelHelp: "اختر القنوات التي يرد عليها الوكيل.",
    enabled: "مفعّلة",
    language: "English",
    invalidLogin: "أدخل البريد الإلكتروني وكلمة المرور",
  },
} as const;

export type TKey = keyof (typeof dict)["en"];

interface LangValue {
  lang: Language;
  dir: "rtl" | "ltr";
  t: (key: TKey) => string;
  toggle: () => void;
  setLang: (l: Language) => void;
}

const LangContext = createContext<LangValue | null>(null);

export function LangProvider({ children, initial = "en" }: { children: ReactNode; initial?: Language }) {
  const [lang, setLang] = useState<Language>(initial);
  const dir = lang === "ar" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
  }, [lang, dir]);

  const value = useMemo<LangValue>(
    () => ({
      lang,
      dir,
      t: (key) => dict[lang][key],
      toggle: () => setLang((l) => (l === "en" ? "ar" : "en")),
      setLang,
    }),
    [lang, dir],
  );
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export function useLang(): LangValue {
  const ctx = useContext(LangContext);
  if (!ctx) throw new Error("useLang must be used inside LangProvider");
  return ctx;
}

export function formatMoney(amount: number, currency: string, lang: Language): string {
  return new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US", { style: "currency", currency }).format(amount);
}

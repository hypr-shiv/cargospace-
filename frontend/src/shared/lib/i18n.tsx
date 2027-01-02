import {
  createContext,
  useContext,
  useState,
  type ReactNode,
} from "react";

export type SupportedLocale = "en" | "hi" | "mr";

const DICTIONARIES: Record<SupportedLocale, Record<string, string>> = {
  en: {
    brand: "CargoShare",
    subtitle: "Pan-India Smart Freight Capacity Marketplace",
    signingInAs: "I am signing in as",
    search: "Search",
    cargo: "Cargo",
    bookings: "Bookings",
    account: "Account",
    journeys: "Journeys",
    publish: "Publish",
    fleet: "Fleet",
    manifest: "Manifest",
    scanQr: "Scan QR",
    deliver: "Deliver",
    signOut: "Sign out",
  },
  hi: {
    brand: "कार्गोशेयर",
    subtitle: "पैन-इंडिया स्मार्ट माल ढुलाई बाज़ार",
    signingInAs: "मैं इस रूप में साइन इन कर रहा हूँ",
    search: "खोजें",
    cargo: "माल",
    bookings: "बुकिंग",
    account: "खाता",
    journeys: "यात्राएँ",
    publish: "जगह जोड़ें",
    fleet: "फ्लीट",
    manifest: "मैनिफेस्ट",
    scanQr: "QR स्कैन",
    deliver: "डिलीवरी",
    signOut: "साइन आउट",
  },
  mr: {
    brand: "कार्गोशेअर",
    subtitle: "संपूर्ण भारत स्मार्ट मालवाहतूक प्लॅटफॉर्म",
    signingInAs: "मी या भूमिकेत साइन इन करत आहे",
    search: "शोधा",
    cargo: "माल",
    bookings: "बुकिंग",
    account: "खाते",
    journeys: "प्रवास",
    publish: "जागा जाहीर करा",
    fleet: "वाहने",
    manifest: "मॅनिफेस्ट",
    scanQr: "QR स्कॅन",
    deliver: "वितरण",
    signOut: "बाहेर पडा",
  },
};

interface I18nContextValue {
  locale: SupportedLocale;
  setLocale: (locale: SupportedLocale) => void;
  t: (key: string) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

function readInitialLocale(): SupportedLocale {
  if (typeof window === "undefined") return "en";
  try {
    const saved = window.localStorage.getItem("cargoshare-locale");
    if (saved === "hi" || saved === "mr" || saved === "en") return saved;
  } catch {
    // ignore storage access issues
  }
  return "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<SupportedLocale>(readInitialLocale);

  function setLocale(next: SupportedLocale) {
    setLocaleState(next);
    try {
      window.localStorage.setItem("cargoshare-locale", next);
    } catch {
      // ignore storage errors
    }
  }

  function t(key: string): string {
    return DICTIONARIES[locale][key] ?? DICTIONARIES.en[key] ?? key;
  }

  return (
    <I18nContext.Provider value={{ locale, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    return {
      locale: "en",
      setLocale: () => {},
      t: (key: string) => DICTIONARIES.en[key] ?? key,
    };
  }
  return ctx;
}

export function LanguageSwitcher() {
  const { locale, setLocale } = useI18n();
  const langs: { code: SupportedLocale; label: string }[] = [
    { code: "en", label: "EN" },
    { code: "hi", label: "हिं" },
    { code: "mr", label: "म" },
  ];
  return (
    <div
      role="group"
      aria-label="Language"
      className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-[10px] font-bold"
    >
      {langs.map(({ code, label }) => (
        <button
          key={code}
          type="button"
          onClick={() => setLocale(code)}
          className={`min-h-7 min-w-7 rounded-md px-1.5 ${
            locale === code
              ? "bg-slate-900 text-white"
              : "text-slate-600 hover:text-slate-900"
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

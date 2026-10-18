/* Lightweight i18n — UI chrome translations with runtime switching.
   Covers the highest-traffic chrome (nav, hero, auth, chat labels); content
   pages (blog/docs) are DB-served and stay English. Add a language by adding
   a dictionary — nothing else to wire. */
import { useEffect, useState } from "react"

export type Lang = "en" | "hi" | "es"
const KEY = "vl_lang"
let current: Lang = (localStorage.getItem(KEY) as Lang) || "en"

export const LANGS: { id: Lang; label: string }[] = [
  { id: "en", label: "EN" },
  { id: "hi", label: "हिं" },
  { id: "es", label: "ES" },
]

type Dict = Record<string, string>

const en: Dict = {
  "nav.features": "Features",
  "nav.pricing": "Pricing",
  "nav.modules": "Modules",
  "nav.docs": "Docs",
  "nav.blog": "Blog",
  "nav.faq": "FAQ",
  "nav.about": "About",
  "nav.contact": "Contact",
  "nav.signin": "Sign in",
  "nav.getStarted": "Get started",
  "hero.eyebrow": "Auscula · hear what your body is saying",
  "hero.h1a": "Your body is talking.",
  "hero.h1b": "We help you listen.",
  "hero.lead": "Describe what you feel or upload any health report — blood work, X-ray, CT, pathology. Auscula answers with real AI, never canned — grounded in a living medical index, live evidence feeds, and your own history.",
  "hero.cta1": "Create free account",
  "hero.cta2": "Analyze a report",
  "auth.welcome": "Welcome back",
  "auth.startTitle": "Start listening to your body",
  "chat.placeholder": "Describe symptoms, ask a follow-up, paste lab values…",
  "chat.send": "Send →",
  "chat.stop": "■ Stop",
}

const hi: Dict = {
  "nav.features": "विशेषताएँ",
  "nav.pricing": "मूल्य",
  "nav.modules": "मॉड्यूल",
  "nav.docs": "दस्तावेज़",
  "nav.blog": "ब्लॉग",
  "nav.faq": "सामान्य प्रश्न",
  "nav.about": "परिचय",
  "nav.contact": "संपर्क",
  "nav.signin": "साइन इन",
  "nav.getStarted": "शुरू करें",
  "hero.eyebrow": "औस्कुला वेदास्त्र · अपने शरीर की बात सुनें",
  "hero.h1a": "आपका शरीर बोल रहा है।",
  "hero.h1b": "हम आपको सुनने में मदद करते हैं।",
  "hero.lead": "जो महसूस हो वह बताएं या कोई भी हेल्थ रिपोर्ट अपलोड करें — ब्लड टेस्ट, एक्स-रे, सीटी, पैथोलॉजी। औस्कुला वास्तविक AI से जवाब देता है — जीवंत मेडिकल इंडेक्स, लाइव सबूत और आपके इतिहास पर आधारित।",
  "hero.cta1": "मुफ़्त खाता बनाएं",
  "hero.cta2": "रिपोर्ट जांचें",
  "auth.welcome": "वापसी पर स्वागत है",
  "auth.startTitle": "अपने शरीर को सुनना शुरू करें",
  "chat.placeholder": "लक्षण बताएं, पूछताछ करें, लैब वैल्यू पेस्ट करें…",
  "chat.send": "भेजें →",
  "chat.stop": "■ रोकें",
}

const es: Dict = {
  "nav.features": "Funciones",
  "nav.pricing": "Precios",
  "nav.modules": "Módulos",
  "nav.docs": "Documentos",
  "nav.blog": "Blog",
  "nav.faq": "Preguntas",
  "nav.about": "Acerca de",
  "nav.contact": "Contacto",
  "nav.signin": "Iniciar sesión",
  "nav.getStarted": "Comenzar",
  "hero.eyebrow": "Auscula · escucha lo que tu cuerpo dice",
  "hero.h1a": "Tu cuerpo está hablando.",
  "hero.h1b": "Te ayudamos a escucharlo.",
  "hero.lead": "Describe lo que sientes o sube cualquier informe de salud — análisis de sangre, radiografías, TC, patología. Auscula responde con IA real, nunca respuestas prefabricadas — basada en un índice médico vivo, evidencia en vivo y tu historial.",
  "hero.cta1": "Crear cuenta gratis",
  "hero.cta2": "Analizar un informe",
  "auth.welcome": "Bienvenido de nuevo",
  "auth.startTitle": "Empieza a escuchar a tu cuerpo",
  "chat.placeholder": "Describe síntomas, haz una pregunta, pega valores de laboratorio…",
  "chat.send": "Enviar →",
  "chat.stop": "■ Detener",
}

const DICTS: Record<Lang, Dict> = { en, hi, es }

export function getLang(): Lang {
  return current
}

export function setLang(l: Lang) {
  current = l
  localStorage.setItem(KEY, l)
  window.dispatchEvent(new CustomEvent("vl-lang-change", { detail: l }))
}

export function t(key: string): string {
  return DICTS[current][key] ?? en[key] ?? key
}

export function useLang(): { lang: Lang; set: (l: Lang) => void } {
  const [lang, setLocal] = useState<Lang>(current)
  useEffect(() => {
    const on = (e: Event) => setLocal((e as CustomEvent<Lang>).detail)
    window.addEventListener("vl-lang-change", on)
    return () => window.removeEventListener("vl-lang-change", on)
  }, [])
  return { lang, set: setLang }
}

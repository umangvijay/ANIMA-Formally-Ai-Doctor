import type { Metadata, Viewport } from "next"
import { Fraunces, Space_Grotesk, JetBrains_Mono } from "next/font/google"
import ClientBoot from "./ClientBoot"
import "../styles.css"
import "../auscula.css"

const serif = Fraunces({ subsets: ["latin"], variable: "--font-serif" })
const sans = Space_Grotesk({ subsets: ["latin"], variable: "--font-sans" })
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" })

export const metadata: Metadata = {
  title: "Auscula — Hear What Your Body Is Saying",
  description:
    "Auscula — hear what your body is saying. Symptom intelligence, any-report analysis, live medical evidence.",
  openGraph: {
    title: "Auscula — Hear What Your Body Is Saying",
    description: "Hear what your body is saying — symptom intelligence with live medical evidence.",
    type: "website",
  },
}

export const viewport: Viewport = { themeColor: "#05070a" }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark">
      <body className={`${serif.variable} ${sans.variable} ${mono.variable}`}>
      <ClientBoot />{children}</body>
    </html>
  )
}

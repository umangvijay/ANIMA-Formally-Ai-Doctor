import type { Metadata, Viewport } from "next"
import { Fraunces, Space_Grotesk, JetBrains_Mono } from "next/font/google"
import ClientBoot from "./ClientBoot"
import "../styles.css"

const serif = Fraunces({ subsets: ["latin"], variable: "--font-serif" })
const sans = Space_Grotesk({ subsets: ["latin"], variable: "--font-sans" })
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" })

export const metadata: Metadata = {
  title: "Anima — The Life Inside the Machine",
  description:
    "Anima — the intelligence that keeps a living system alive. Home of Ascula, the AI doctor who lives inside.",
  openGraph: {
    title: "Anima — The Life Inside the Machine",
    description: "The intelligence that keeps a living system alive — it heals it, runs it, and helps it grow.",
    type: "website",
  },
}

export const viewport: Viewport = { themeColor: "#070403" }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark">
      <body className={`${serif.variable} ${sans.variable} ${mono.variable}`}>
      <ClientBoot />{children}</body>
    </html>
  )
}

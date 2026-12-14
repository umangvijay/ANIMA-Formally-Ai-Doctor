import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Anima — the life inside the machine",
  description:
    "One body of knowledge: Auscula the AI Doctor, Agent OS the autonomic automation floor, and the Resume Atelier. A living-system frontend.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#070403",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" data-theme="night">
      <body>{children}</body>
    </html>
  );
}

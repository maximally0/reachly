import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { MotionProvider } from "@/components/motion/motion-provider";
import { site } from "@/lib/site";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
  display: "swap",
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "Reachly — your outbound engine",
    template: "%s — Reachly",
  },
  description: site.description,
  applicationName: "Reachly",
  keywords: [
    "outbound",
    "open source",
    "self-hosted",
    "prospect discovery",
    "email verification",
    "AI personalization",
  ],
  openGraph: {
    title: "Reachly — your outbound engine",
    description: site.description,
    siteName: "Reachly",
    type: "website",
  },
};

export const viewport: Viewport = {
  themeColor: "#1475E8",
  colorScheme: "light",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable}`}>
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        <MotionProvider>{children}</MotionProvider>
      </body>
    </html>
  );
}

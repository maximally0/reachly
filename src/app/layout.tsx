import type { Metadata, Viewport } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import { site } from "@/lib/site";
import "./globals.css";

export const metadata: Metadata = {
  ...(process.env.REACHLY_SITE_URL
    ? { metadataBase: new URL(process.env.REACHLY_SITE_URL) }
    : {}),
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
    ...(process.env.REACHLY_SITE_URL
      ? {
          images: [
            {
              url: "/images/reachly-social.jpg",
              width: 1200,
              height: 630,
              alt: "Reachly. Your outbound engine.",
            },
          ],
        }
      : {}),
  },
};

export const viewport: Viewport = {
  themeColor: "#1475E8",
  colorScheme: "light",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}

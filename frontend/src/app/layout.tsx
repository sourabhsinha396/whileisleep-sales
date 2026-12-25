import type { Metadata } from "next";
import { Geist_Mono, Plus_Jakarta_Sans } from "next/font/google";
import type { ReactNode } from "react";

import { Toaster } from "@/components/ui/sonner";
import { QueryProvider } from "@/lib/query";
import { ThemeProvider } from "@/lib/theme";
import "./globals.css";

const sans = Plus_Jakarta_Sans({
  variable: "--font-jakarta",
  subsets: ["latin"],
});
const mono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

const OG = {
  url: "/brand/og.jpg",
  width: 1920,
  height: 1240,
  alt: "Someone asleep, wrapped in a duvet, with the whileisleep logo",
};

export const metadata: Metadata = {
  title: "whileisleep sales",
  description:
    "Find customers with the Claude or ChatGPT you already pay for. No API key, no AI bill.",
  icons: "/brand/logo.png",
  // The picture a link to us shows in a chat or a post. It needs the full address of the site.
  metadataBase: new URL(process.env.SITE_URL || "http://localhost:3014"),
  openGraph: { siteName: "whileisleep sales", type: "website", images: [OG] },
  twitter: { card: "summary_large_image", images: [OG.url] },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      className={`${sans.variable} ${mono.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="flex h-full flex-col overflow-hidden">
        <ThemeProvider>
          <QueryProvider>{children}</QueryProvider>
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}

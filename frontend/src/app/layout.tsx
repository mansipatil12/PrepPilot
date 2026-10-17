import type { Metadata, Viewport } from "next";
import { Atkinson_Hyperlegible, Literata } from "next/font/google";

import { ThemeProvider } from "@/components/theme-provider";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider } from "@/lib/auth";

import "./globals.css";

// Atkinson Hyperlegible was designed for low-vision readers: open, unambiguous letterforms
// (I/l/1, 0/O) that stay easy on tired eyes. Literata was designed for long-form reading on
// screens and sets the headings. Both are self-hosted by next/font with size-adjusted
// fallbacks (both are in next/font's metrics table), so there's no layout shift while they
// load. Monospace text (timers) uses the system's monospace font.
const sans = Atkinson_Hyperlegible({
  variable: "--font-sans-face",
  weight: ["400", "700"],
  subsets: ["latin"],
  display: "swap",
});

const heading = Literata({
  variable: "--font-heading-face",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Adaptive Study OS", template: "%s · Adaptive Study OS" },
  description: "Personalized, adaptive exam preparation.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#eef1f4" },
    { media: "(prefers-color-scheme: dark)", color: "#141920" },
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // next-themes sets the theme class on <html> before React hydrates.
    <html
      lang="en"
      suppressHydrationWarning
      className={`${sans.variable} ${heading.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-background text-foreground">
        <ThemeProvider>
          <AuthProvider>{children}</AuthProvider>
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}

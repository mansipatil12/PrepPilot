import Link from "next/link";

import { Logo } from "@/components/logo";
import { HeaderAuthLink } from "@/components/marketing/hero-actions";

/** Header for the public pages (landing, privacy, terms). */
export function SiteHeader() {
  return (
    <header className="border-b">
      <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <Link
          href="/"
          aria-label="PrepPilot, home"
          className="rounded-sm font-heading text-lg font-semibold tracking-tight outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <Logo />
        </Link>
        <nav aria-label="Account">
          <HeaderAuthLink />
        </nav>
      </div>
    </header>
  );
}

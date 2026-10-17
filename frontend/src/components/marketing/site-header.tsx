import Link from "next/link";

import { HeaderAuthLink } from "@/components/marketing/hero-actions";

/** Header for the public pages (landing, privacy, terms). */
export function SiteHeader() {
  return (
    <header className="border-b">
      <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <Link
          href="/"
          className="rounded-sm font-semibold tracking-tight outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          Adaptive Study OS
        </Link>
        <nav aria-label="Account">
          <HeaderAuthLink />
        </nav>
      </div>
    </header>
  );
}

import Link from "next/link";

import { ThemeToggle } from "@/components/theme-toggle";

const linkClass =
  "rounded-sm underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

/** Footer for the public pages. */
export function SiteFooter() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-4 px-4 py-10 text-sm text-muted-foreground sm:flex-row sm:items-start sm:justify-between sm:px-6">
        <div className="flex flex-col gap-1">
          <p className="font-medium text-foreground">A CBSE Class 12 Artificial Intelligence capstone project</p>
          <p>Team: [names]</p>
        </div>
        <div className="flex flex-col gap-4 sm:items-end">
          <nav aria-label="Legal">
            <ul className="flex gap-6">
              <li>
                <Link href="/privacy" className={linkClass}>
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link href="/terms" className={linkClass}>
                  Terms of Use
                </Link>
              </li>
            </ul>
          </nav>
          <ThemeToggle className="w-fit" />
        </div>
      </div>
    </footer>
  );
}

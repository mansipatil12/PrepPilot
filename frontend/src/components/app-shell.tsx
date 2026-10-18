"use client";

import { Dialog as DialogPrimitive } from "@base-ui/react/dialog";
import { LogOutIcon, MenuIcon, XIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import { AppNav } from "@/components/app-nav";
import { StreakChip } from "@/components/streak-chip";
import { Logo } from "@/components/logo";
import { ProviderNotice } from "@/components/provider-notice";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/lib/auth";

/**
 * Layout for signed-in pages: grouped navigation (a sidebar on wide screens, a drawer on
 * phones), the demo-mode notice and the page itself.
 *
 * Everything renders straight away, including the page, so navigation is instant and Next can
 * prerender each page's static shell. Pages hold back their API calls until the session is
 * confirmed (`useResource` waits for it) and show skeletons meanwhile, so a signed-out visitor
 * never sees anyone's data; they're sent to /login once the check fails.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (status === "unauthenticated") router.replace("/login");
  }, [status, router]);

  return (
    <div className="flex flex-1">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-sheet focus:px-3 focus:py-2 focus:text-ink"
      >
        Skip to content
      </a>

      {/* The double red rule is the margin of an exercise book. */}
      <aside className="sticky top-0 hidden h-svh w-60 shrink-0 flex-col border-r-[5px] border-double border-margin/55 bg-paper lg:flex">
        <div className="px-5 pt-4 pb-3">
          <Brand />
        </div>
        <nav aria-label="Main" className="flex-1 overflow-y-auto px-2 pb-4">
          <AppNav idPrefix="side" dense />
        </nav>
        <div className="flex flex-col gap-2 border-t px-3 py-3">
          <ThemeToggle />
          <Account />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b bg-paper/95 px-4 py-2.5 backdrop-blur-sm lg:hidden">
          <Brand />
          <div className="flex items-center gap-2">
          <StreakChip />
          <DialogPrimitive.Root open={menuOpen} onOpenChange={setMenuOpen}>
            <DialogPrimitive.Trigger render={<Button variant="outline" size="sm" />}>
              <MenuIcon aria-hidden />
              Menu
            </DialogPrimitive.Trigger>
            <DialogPrimitive.Portal>
              <DialogPrimitive.Backdrop className="fixed inset-0 z-40 bg-ink/30 data-open:animate-in data-open:fade-in-0" />
              <DialogPrimitive.Popup className="fixed inset-y-0 left-0 z-50 flex w-[min(20rem,88vw)] flex-col border-r-[5px] border-double border-margin/55 bg-paper outline-none data-open:animate-in data-open:slide-in-from-left">
                <div className="flex items-center justify-between px-4 pt-3 pb-2">
                  <DialogPrimitive.Title className="font-heading text-base font-semibold">Menu</DialogPrimitive.Title>
                  <DialogPrimitive.Close render={<Button variant="ghost" size="icon-sm" />}>
                    <XIcon aria-hidden />
                    <span className="sr-only">Close menu</span>
                  </DialogPrimitive.Close>
                </div>
                <nav aria-label="Main" className="flex-1 overflow-y-auto px-2 pb-4">
                  <AppNav idPrefix="drawer" onNavigate={() => setMenuOpen(false)} />
                </nav>
                <div className="flex flex-col gap-2 border-t px-3 py-3">
                  <ThemeToggle />
                  <Account />
                </div>
              </DialogPrimitive.Popup>
            </DialogPrimitive.Portal>
          </DialogPrimitive.Root>
          </div>
        </header>

        {/* Wide screens: a slim strip that stays at the top while scrolling. Phones: the chip is in the header. */}
        <div className="sticky top-0 z-30 hidden justify-end px-6 py-1.5 lg:flex lg:px-10">
          <StreakChip />
        </div>

        <ProviderNotice />
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 outline-none sm:px-6 lg:px-10">
          {children}
        </main>
        <AppFooter />
      </div>
    </div>
  );
}

function Brand() {
  return (
    <Link href="/dashboard" aria-label="PrepPilot, dashboard" className="font-heading text-lg leading-tight font-semibold text-ink">
      <Logo />
    </Link>
  );
}

function Account() {
  const { status, user, logout } = useAuth();
  const router = useRouter();

  async function onLogout() {
    await logout();
    router.replace("/login");
  }

  return (
    <div className="flex items-center justify-between gap-2">
      {status === "authenticated" && user ? (
        <span className="min-w-0 truncate text-sm text-pencil" title={user.email}>
          {user.display_name}
        </span>
      ) : (
        <Skeleton className="h-4 w-24" aria-hidden />
      )}
      <Button variant="ghost" size="sm" onClick={onLogout} disabled={status !== "authenticated"}>
        <LogOutIcon aria-hidden />
        Sign out
      </Button>
    </div>
  );
}

export function AppFooter() {
  return (
    <footer className="border-t px-4 py-5 text-sm text-pencil sm:px-6 lg:px-10">
      <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <p>A CBSE Class 12 AI capstone project.</p>
        <ul className="flex gap-4">
          <li>
            <Link href="/privacy" className="underline-offset-4 hover:text-ink hover:underline">
              Privacy
            </Link>
          </li>
          <li>
            <Link href="/terms" className="underline-offset-4 hover:text-ink hover:underline">
              Terms
            </Link>
          </li>
        </ul>
      </div>
    </footer>
  );
}

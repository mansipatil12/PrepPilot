"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect } from "react";
import type { ReactNode } from "react";

import { ProviderNotice } from "@/components/provider-notice";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/planner", label: "Plan" },
  { href: "/syllabus", label: "Syllabus" },
  { href: "/assessments", label: "Diagnostics" },
  { href: "/revision", label: "Revision" },
  { href: "/resources", label: "Learn" },
  { href: "/materials", label: "Materials" },
  { href: "/ask", label: "Ask my notes" },
  { href: "/handwritten", label: "Handwritten notes" },
  { href: "/mistakes", label: "Mistakes" },
  { href: "/mock-tests", label: "Mock tests" },
  { href: "/past-papers", label: "Past papers" },
  { href: "/weekly", label: "Weekly" },
  { href: "/analytics", label: "Analytics" },
  { href: "/model-lab", label: "Model Lab" },
  { href: "/rescue", label: "Rescue" },
  { href: "/exams", label: "Exams" },
  { href: "/settings", label: "Settings" },
  { href: "/account", label: "Account" },
] as const;

/** Layout for signed-in pages: top navigation, provider notice, and a session guard. */
export function AppShell({ children }: { children: ReactNode }) {
  const { status, user, logout } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "unauthenticated") router.replace("/login");
  }, [status, router]);

  async function onLogout() {
    await logout();
    router.replace("/login");
  }

  if (status !== "authenticated" || !user) {
    return (
      <div className="flex flex-1 items-center justify-center p-8 text-muted-foreground" aria-busy="true">
        Loading…
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-background focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-b">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/dashboard" className="font-semibold">
            Adaptive Study OS
          </Link>
          <Suspense fallback={<MainNav pathname={null} />}>
            <CurrentMainNav />
          </Suspense>
          <div className="flex items-center gap-3 text-sm">
            <span className="text-muted-foreground">{user.display_name}</span>
            <Button variant="outline" size="sm" onClick={onLogout}>
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <ProviderNotice />
      <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        {children}
      </main>
    </div>
  );
}

// The pathname of a dynamic route is only known at request time, so the active-link
// highlight is read behind a Suspense boundary (the fallback is the same nav, unhighlighted).
function CurrentMainNav() {
  return <MainNav pathname={usePathname()} />;
}

function MainNav({ pathname }: { pathname: string | null }) {
  return (
    <nav aria-label="Main" className="flex flex-1 flex-wrap gap-1">
      {NAV.map((item) => {
        const active = pathname != null && (pathname === item.href || pathname.startsWith(`${item.href}/`));
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "rounded-md px-3 py-1.5 text-sm text-muted-foreground hover:bg-muted hover:text-foreground",
              active && "bg-muted font-medium text-foreground",
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

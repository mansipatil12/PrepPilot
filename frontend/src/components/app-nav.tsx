"use client";

import {
  ArchiveIcon,
  CalendarCheckIcon,
  CalendarClockIcon,
  CalendarDaysIcon,
  ChartLineIcon,
  ClipboardCheckIcon,
  FileTextIcon,
  FlaskConicalIcon,
  LayoutDashboardIcon,
  LifeBuoyIcon,
  ListTreeIcon,
  MessageSquareTextIcon,
  NotebookPenIcon,
  PenLineIcon,
  PlayCircleIcon,
  RepeatIcon,
  SettingsIcon,
  TimerIcon,
  UserRoundIcon,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useRef } from "react";

import { useAuthStatus } from "@/lib/auth";
import { prefetchRoute } from "@/lib/queries";
import { cn } from "@/lib/utils";

export type NavItem = { href: string; label: string; Icon: LucideIcon };
export type NavGroup = { title: string; items: NavItem[] };

/** Every signed-in page, grouped by what the student is doing. */
export const NAV_GROUPS: NavGroup[] = [
  {
    title: "Plan",
    items: [
      { href: "/dashboard", label: "Dashboard", Icon: LayoutDashboardIcon },
      { href: "/planner", label: "Study plan", Icon: CalendarDaysIcon },
      { href: "/exams", label: "Exam dates", Icon: CalendarClockIcon },
      { href: "/revision", label: "Revision", Icon: RepeatIcon },
      { href: "/rescue", label: "Exam rescue", Icon: LifeBuoyIcon },
    ],
  },
  {
    title: "Learn",
    items: [
      { href: "/syllabus", label: "Syllabus", Icon: ListTreeIcon },
      { href: "/resources", label: "Lessons", Icon: PlayCircleIcon },
      { href: "/materials", label: "Materials", Icon: FileTextIcon },
      { href: "/ask", label: "Ask my notes", Icon: MessageSquareTextIcon },
      { href: "/handwritten", label: "Handwritten notes", Icon: PenLineIcon },
    ],
  },
  {
    title: "Practice",
    items: [
      { href: "/assessments", label: "Diagnostics", Icon: ClipboardCheckIcon },
      { href: "/mistakes", label: "Mistake notebook", Icon: NotebookPenIcon },
      { href: "/mock-tests", label: "Mock tests", Icon: TimerIcon },
      { href: "/past-papers", label: "Past papers", Icon: ArchiveIcon },
    ],
  },
  {
    title: "Insights",
    items: [
      { href: "/weekly", label: "Weekly review", Icon: CalendarCheckIcon },
      { href: "/analytics", label: "Analytics", Icon: ChartLineIcon },
      { href: "/model-lab", label: "Model Lab", Icon: FlaskConicalIcon },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/settings", label: "Settings", Icon: SettingsIcon },
      { href: "/account", label: "Account and devices", Icon: UserRoundIcon },
    ],
  },
];

export function isActive(pathname: string | null, href: string): boolean {
  return pathname != null && (pathname === href || pathname.startsWith(`${href}/`));
}

/**
 * The grouped navigation. The pathname of a dynamic route is only known at request time, so
 * the active-link highlight is read behind a Suspense boundary (the fallback is the same nav,
 * unhighlighted).
 */
type NavProps = {
  onNavigate?: () => void;
  idPrefix: string;
  /** Compact rows, so every group fits a laptop-height sidebar; the phone drawer uses roomier touch targets. */
  dense?: boolean;
};

export function AppNav(props: NavProps) {
  return (
    <Suspense fallback={<NavList pathname={null} {...props} />}>
      <CurrentNavList {...props} />
    </Suspense>
  );
}

function CurrentNavList(props: NavProps) {
  const pathname = usePathname();
  const ref = useRef<HTMLDivElement>(null);
  // Keep the current page's link in view when the list is taller than the screen.
  useEffect(() => {
    ref.current?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: "nearest" });
  }, [pathname]);
  return (
    <div ref={ref}>
      <NavList pathname={pathname} {...props} />
    </div>
  );
}

function NavList({ pathname, onNavigate, idPrefix, dense = false }: NavProps & { pathname: string | null }) {
  const status = useAuthStatus();
  // Warm the destination's data while the pointer is on its way (or the link has focus).
  const warm = (href: string) => {
    if (status === "authenticated") prefetchRoute(href);
  };

  return (
    <div className={cn("flex flex-col", dense ? "gap-2.5" : "gap-4")}>
      {NAV_GROUPS.map((group) => {
        const headingId = `${idPrefix}-${group.title.toLowerCase()}`;
        return (
          <section key={group.title} aria-labelledby={headingId}>
            <h2 id={headingId} className="mb-0.5 px-3 font-sans text-xs font-semibold text-pencil">
              {group.title}
            </h2>
            <ul className="flex flex-col">
              {group.items.map(({ href, label, Icon }) => {
                const active = isActive(pathname, href);
                return (
                  <li key={href}>
                    <Link
                      href={href}
                      aria-current={active ? "page" : undefined}
                      onClick={onNavigate}
                      onMouseEnter={() => warm(href)}
                      onFocus={() => warm(href)}
                      onTouchStart={() => warm(href)}
                      className={cn(
                        "relative flex items-center gap-2.5 rounded-md px-3 text-sm text-pencil hover:bg-wash hover:text-ink",
                        dense ? "py-1 leading-snug" : "py-2.5",
                        active &&
                          "bg-pen-soft font-medium text-ink before:absolute before:inset-y-1.5 before:left-0 before:w-[3px] before:rounded-full before:bg-pen",
                      )}
                    >
                      <Icon className={cn("size-4 shrink-0", active ? "text-pen" : "text-pencil")} aria-hidden />
                      {label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

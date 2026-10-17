import type { ReactNode } from "react";

import { SiteFooter } from "@/components/marketing/site-footer";
import { SiteHeader } from "@/components/marketing/site-header";

export type LegalSection = { id: string; title: string; body: ReactNode };

export const LAST_UPDATED = "17 October 2026";
export const CONTACT = "[team or school contact]";

// Reading styles for the policy text (the project has no typography plugin).
const prose = [
  "[&_p]:mt-4 [&_p]:leading-7",
  "[&_ul]:mt-4 [&_ul]:flex [&_ul]:list-disc [&_ul]:flex-col [&_ul]:gap-2 [&_ul]:pl-5 [&_li]:leading-7",
  "[&_ul_ul]:mt-2",
  "[&_h3]:mt-8 [&_h3]:font-semibold",
  "[&_a]:underline [&_a]:underline-offset-4",
  "[&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:py-0.5 [&_code]:text-[0.9em]",
  "[&_table]:mt-4 [&_table]:w-full [&_table]:border-collapse [&_table]:text-sm",
  "[&_th]:border-b [&_th]:py-2 [&_th]:pr-4 [&_th]:text-left [&_th]:align-top [&_th]:font-semibold",
  "[&_td]:border-b [&_td]:py-2 [&_td]:pr-4 [&_td]:align-top",
].join(" ");

export function Placeholder({ children }: { children: ReactNode }) {
  return <mark className="rounded bg-muted px-1 font-medium text-foreground">{children}</mark>;
}

/** Long-form layout for the privacy policy and terms: notice, contents, then numbered sections. */
export function LegalPage({
  title,
  intro,
  sections,
}: {
  title: string;
  intro: ReactNode;
  sections: LegalSection[];
}) {
  return (
    <>
      <SiteHeader />
      <main id="main" className="mx-auto w-full max-w-[75ch] flex-1 px-4 pt-12 pb-24 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
        <p className="mt-3 text-sm text-muted-foreground">Last updated: {LAST_UPDATED}</p>

        <aside aria-label="About this document" className="mt-8 rounded-lg border-l-4 border-foreground bg-muted p-4">
          <p className="leading-7">
            This is a student project, not a commercial service. It is written to describe accurately how this app
            handles data; it is not legal advice.
          </p>
        </aside>

        <div className={`mt-8 text-lg ${prose}`}>{intro}</div>

        <nav aria-labelledby="toc-title" className="mt-10 border-y py-6">
          <h2 id="toc-title" className="font-semibold">
            Contents
          </h2>
          <ol className="mt-3 flex list-decimal flex-col gap-1.5 pl-6">
            {sections.map((s) => (
              <li key={s.id}>
                <a
                  href={`#${s.id}`}
                  className="rounded-sm underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {s.title}
                </a>
              </li>
            ))}
          </ol>
        </nav>

        {sections.map((s, i) => (
          <section key={s.id} id={s.id} aria-labelledby={`${s.id}-title`} className="mt-12 scroll-mt-6">
            <h2 id={`${s.id}-title`} className="text-2xl font-semibold tracking-tight">
              {i + 1}. {s.title}
            </h2>
            <div className={prose}>{s.body}</div>
          </section>
        ))}
      </main>
      <SiteFooter />
    </>
  );
}

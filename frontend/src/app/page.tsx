import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-6 px-4 py-16">
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Adaptive Study OS</h1>
      <p className="text-lg text-muted-foreground">
        A study plan built from your syllabus, your exam dates, and what you can actually
        demonstrate in assessments. It changes as you learn.
      </p>
      <div className="flex flex-wrap gap-3">
        <Link href="/register" className={buttonVariants({ size: "lg" })}>
          Create an account
        </Link>
        <Link href="/login" className={buttonVariants({ size: "lg", variant: "outline" })}>
          Sign in
        </Link>
      </div>
    </main>
  );
}

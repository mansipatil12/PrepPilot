"use client";

import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";

/**
 * The only client code on the public pages. The prerendered HTML shows the signed-out links;
 * once the existing session check (AuthProvider) confirms a session they become "Go to dashboard".
 */
export function HeroActions() {
  const { status } = useAuth();

  if (status === "authenticated") {
    return (
      <div className="flex flex-wrap gap-3">
        <Link href="/dashboard" className={buttonVariants({ size: "lg", className: "h-11 px-5 text-base" })}>
          Go to dashboard
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap gap-3">
      <Link href="/register" className={buttonVariants({ size: "lg", className: "h-11 px-5 text-base" })}>
        Sign up
      </Link>
      <Link
        href="/login"
        className={buttonVariants({ size: "lg", variant: "outline", className: "h-11 px-5 text-base" })}
      >
        Sign in
      </Link>
    </div>
  );
}

export function HeaderAuthLink() {
  const { status } = useAuth();
  const signedIn = status === "authenticated";
  return (
    <Link href={signedIn ? "/dashboard" : "/login"} className={buttonVariants({ variant: "ghost" })}>
      {signedIn ? "Go to dashboard" : "Sign in"}
    </Link>
  );
}

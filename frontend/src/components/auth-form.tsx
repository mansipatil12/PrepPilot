"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { FormEvent } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth";

type Mode = "login" | "register";

const COPY: Record<Mode, { title: string; description: string; submit: string }> = {
  login: { title: "Sign in", description: "Welcome back.", submit: "Sign in" },
  register: {
    title: "Create your account",
    description: "Start building a study plan around your exams.",
    submit: "Create account",
  },
};

export function AuthForm({ mode }: { mode: Mode }) {
  const router = useRouter();
  const { refresh } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const copy = COPY[mode];

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "");
    const password = String(form.get("password") ?? "");

    setPending(true);
    setError(null);
    const { error: apiError } =
      mode === "login"
        ? await api.POST("/auth/login", { body: { email, password } })
        : await api.POST("/auth/register", {
            body: { email, password, display_name: String(form.get("display_name") ?? "") },
          });
    setPending(false);

    if (apiError) {
      setError(errorMessage(apiError));
      return;
    }
    await refresh();
    router.push("/dashboard");
  }

  return (
    <Card className="w-full max-w-sm">
      <CardHeader>
        <CardTitle>
          <h1 className="text-xl">{copy.title}</h1>
        </CardTitle>
        <CardDescription>{copy.description}</CardDescription>
      </CardHeader>
      <form onSubmit={onSubmit}>
        <CardContent className="flex flex-col gap-4">
          {error && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          {mode === "register" && (
            <div className="flex flex-col gap-2">
              <Label htmlFor="display_name">Name</Label>
              <Input id="display_name" name="display_name" autoComplete="nickname" required maxLength={100} />
            </div>
          )}
          <div className="flex flex-col gap-2">
            <Label htmlFor="email">Email</Label>
            <Input id="email" name="email" type="email" autoComplete="email" required />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              name="password"
              type="password"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              required
              minLength={mode === "register" ? 8 : undefined}
              maxLength={128}
              aria-describedby={mode === "register" ? "password-hint" : undefined}
            />
            {mode === "register" && (
              <p id="password-hint" className="text-sm text-muted-foreground">
                At least 8 characters.
              </p>
            )}
          </div>
        </CardContent>
        <CardFooter className="mt-6 flex flex-col gap-3">
          <Button type="submit" className="w-full" disabled={pending}>
            {pending ? "Please wait…" : copy.submit}
          </Button>
          {mode === "register" && (
            <p className="text-sm text-muted-foreground">
              By creating an account you agree to the{" "}
              <Link href="/terms" className="underline underline-offset-4">Terms</Link> and{" "}
              <Link href="/privacy" className="underline underline-offset-4">Privacy Policy</Link>.
            </p>
          )}
          <p className="text-sm text-muted-foreground">
            {mode === "login" ? (
              <>
                New here? <Link href="/register" className="underline underline-offset-4">Create an account</Link>
              </>
            ) : (
              <>
                Already have an account? <Link href="/login" className="underline underline-offset-4">Sign in</Link>
              </>
            )}
          </p>
        </CardFooter>
      </form>
    </Card>
  );
}

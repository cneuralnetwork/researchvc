"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { auth } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Logo } from "@/components/shell/sidebar";

function safeNext(n: string | null): string {
  // only allow same-origin relative paths
  return n && n.startsWith("/") && !n.startsWith("//") ? n : "/projects";
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const sp = useSearchParams();
  const qc = useQueryClient();
  const [email, setEmail] = React.useState("");
  const [name, setName] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setPending(true);
    try {
      if (mode === "login") await auth.login(email, password);
      else await auth.register(email, name, password);
      qc.clear();
      router.replace(safeNext(sp.get("next")));
    } catch (err) {
      setError((err as Error).message);
      setPending(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-subtle p-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center justify-center gap-2">
          <Logo className="size-5" />
          <span className="text-[15px] font-semibold">ResearchVC</span>
        </div>
        <div className="rounded-lg border border-border bg-bg p-5">
          <h1 className="text-[15px] font-semibold">{mode === "login" ? "Sign in" : "Create an account"}</h1>
          <p className="mt-0.5 text-[13px] text-fg-muted">
            {mode === "login" ? "Version control for scientific research." : "A personal workspace is created for you."}
          </p>
          <form className="mt-4 space-y-3" onSubmit={submit} noValidate={false}>
            {mode === "register" ? (
              <Field label="Name" htmlFor="name">
                <Input id="name" autoComplete="name" required value={name} onChange={(e) => setName(e.target.value)} />
              </Field>
            ) : null}
            <Field label="Email" htmlFor="email">
              <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Password" htmlFor="password" hint={mode === "register" ? "At least 10 characters." : undefined}>
              <Input
                id="password"
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                minLength={mode === "register" ? 10 : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Field>
            {error ? (
              <p role="alert" className="text-[13px] text-danger">
                {error}
              </p>
            ) : null}
            <Button type="submit" variant="primary" className="w-full" disabled={pending}>
              {pending ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
            </Button>
          </form>
        </div>
        <p className="mt-4 text-center text-[13px] text-fg-muted">
          {mode === "login" ? (
            <>
              No account?{" "}
              <Link href="/register" className="text-accent hover:underline">
                Register
              </Link>
            </>
          ) : (
            <>
              Already registered?{" "}
              <Link href="/login" className="text-accent hover:underline">
                Sign in
              </Link>
            </>
          )}
        </p>
      </div>
    </main>
  );
}

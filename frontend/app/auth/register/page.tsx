"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Field, Notice, Submit } from "@/components/ui";
import { homeFor, useAuth } from "@/context/AuthContext";
import { api, errorText } from "@/lib/api";

export default function RegisterPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "", again: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.password !== form.again) {
      setError("The two passwords don't match.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      await api("/auth/register", { json: { name: form.name, email: form.email, password: form.password } });
      router.push(homeFor(await login(form.email, form.password)));
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <div className="max-w-md mx-auto glass-card p-8 space-y-6 my-6">
      <div>
        <h1 className="text-2xl font-bold">Create an account</h1>
        <p className="text-sm text-muted-foreground mt-1">This is a demo, so please use made-up details.</p>
      </div>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Full name" htmlFor="name">
          <input id="name" autoComplete="name" required minLength={2} maxLength={100} value={form.name} onChange={set("name")} className="form-input" />
        </Field>
        <Field label="Email" htmlFor="email">
          <input id="email" type="email" autoComplete="username" required value={form.email} onChange={set("email")} className="form-input" />
        </Field>
        <Field label="Password" htmlFor="password" hint="At least 8 characters.">
          <input id="password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={form.password} onChange={set("password")} className="form-input" />
        </Field>
        <Field label="Password again" htmlFor="again">
          <input id="again" type="password" autoComplete="new-password" required value={form.again} onChange={set("again")} className="form-input" />
        </Field>
        {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
        <Submit busy={busy} busyText="Creating..." className="w-full">Create account</Submit>
      </form>
      <p className="text-sm text-muted-foreground">
        Already have one? <Link href="/auth/login" className="text-primary font-semibold hover:underline">Sign in</Link>
      </p>
    </div>
  );
}

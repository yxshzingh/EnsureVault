"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { Field, Notice, Submit } from "@/components/ui";
import { homeFor, useAuth } from "@/context/AuthContext";
import { errorText } from "@/lib/api";

// Demo accounts only exist when the database was filled with demo data.
const SHOW_DEMO = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";
const DEMO_PASSWORD = "EnsureVault-Demo";
const DEMO = [
  { role: "Customer", email: "amit.patel@email.com", about: "Has policies, a payment to make and claims" },
  { role: "New customer", email: "kavya.nair@email.com", about: "Waiting for an identity check" },
  { role: "Agent", email: "rajesh.sharma@ensurevault.com", about: "Checks identities and approves policies" },
  { role: "Claims manager", email: "manager@ensurevault.com", about: "Reviews and decides claims" },
  { role: "Admin", email: "admin@ensurevault.com", about: "Sees company figures and the activity log" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const signIn = async (withEmail: string, withPassword: string) => {
    setError("");
    setBusy(true);
    try {
      router.push(homeFor(await login(withEmail, withPassword)));
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };

  return (
    <div className={`mx-auto grid gap-8 py-6 ${SHOW_DEMO ? "max-w-4xl md:grid-cols-2" : "max-w-md"}`}>
      <div className="glass-card p-8 space-y-6 h-fit">
        <div>
          <ShieldCheck className="w-8 h-8 text-primary mb-3" />
          <h1 className="text-2xl font-bold">Sign in</h1>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            signIn(email, password);
          }}
          className="space-y-4"
        >
          <Field label="Email" htmlFor="email">
            <input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className="form-input" />
          </Field>
          <Field label="Password" htmlFor="password">
            <input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} className="form-input" />
          </Field>
          {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
          <Submit busy={busy} busyText="Signing in..." className="w-full">Sign in</Submit>
        </form>
        <p className="text-sm text-muted-foreground">
          New here? <Link href="/auth/register" className="text-primary font-semibold hover:underline">Create an account</Link>
        </p>
      </div>
      {SHOW_DEMO && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold">Or try a demo account</h2>
          <p className="text-sm text-muted-foreground">One click signs you in. Everyone shares these accounts, so don&apos;t enter anything private.</p>
          {DEMO.map((d) => (
            <button key={d.email} type="button" disabled={busy} onClick={() => signIn(d.email, DEMO_PASSWORD)} className="w-full text-left p-4 rounded-lg border border-border bg-card hover:border-primary/40 hover:shadow-md transition-all disabled:opacity-50">
              <span className="font-semibold">{d.role}</span>
              <span className="block text-sm text-muted-foreground">{d.about}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

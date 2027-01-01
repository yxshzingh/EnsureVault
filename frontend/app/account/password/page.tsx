"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Field, Loading, Notice, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { HOME, useAuth } from "@/context/AuthContext";
import { api, errorText } from "@/lib/api";

export default function PasswordPage() {
  const { user, loading, refresh } = useAuth();
  const { toast } = useToast();
  const router = useRouter();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!loading && !user) router.replace("/auth/login");
  }, [loading, user, router]);

  if (!user) return <Loading />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api("/auth/change-password", { json: { current_password: current, new_password: next } });
      await refresh();
      toast("Password changed. Other devices have been signed out.", "success");
      router.push(HOME[user.role]);
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <div className="max-w-md mx-auto glass-card p-8 space-y-6 my-6">
      <h1 className="text-2xl font-bold">{user.must_change_password ? "Choose your own password" : "Change your password"}</h1>
      {user.must_change_password && <Notice>Your temporary password only works once. Choose a new one to continue.</Notice>}
      <form onSubmit={submit} className="space-y-4">
        <Field label={user.must_change_password ? "Temporary password" : "Current password"} htmlFor="current">
          <input id="current" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} className="form-input" />
        </Field>
        <Field label="New password" htmlFor="next" hint="At least 8 characters.">
          <input id="next" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={next} onChange={(e) => setNext(e.target.value)} className="form-input" />
        </Field>
        {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
        <Submit busy={busy} className="w-full">Save password</Submit>
      </form>
    </div>
  );
}

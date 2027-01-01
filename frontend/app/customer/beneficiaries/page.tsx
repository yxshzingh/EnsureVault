"use client";

import { useState } from "react";
import Link from "next/link";
import { Plus, Trash2 } from "lucide-react";
import { Empty, Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useApi } from "@/hooks/useApi";
import { api, errorText } from "@/lib/api";
import type { Nominee, Policy } from "@/lib/types";

const total = (people: Nominee[]) => people.reduce((sum, n) => sum + n.share_percent, 0);

function AddForm({ policy, left, onDone }: { policy: Policy; left: number; onDone: () => void }) {
  const [form, setForm] = useState({ name: "", relation: "", share: String(left) });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: e.target.value });
  const id = (name: string) => `${name}-${policy.policy_id}`;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/policies/nominees", { json: { policy_id: policy.policy_id, nominee_name: form.name, relation: form.relation, share_percent: form.share } });
      onDone();
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4 pt-4 border-t border-border">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Field label="Name" htmlFor={id("name")}><input id={id("name")} required minLength={2} maxLength={100} value={form.name} onChange={set("name")} className="form-input" /></Field>
        <Field label="Relation to you" htmlFor={id("relation")}><input id={id("relation")} required minLength={2} maxLength={50} value={form.relation} onChange={set("relation")} className="form-input" /></Field>
        <Field label={`Share (up to ${left}%)`} htmlFor={id("share")}><input id={id("share")} type="number" required min="0.01" max={left} step="0.01" value={form.share} onChange={set("share")} className="form-input" /></Field>
      </div>
      {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
      <div className="flex gap-3"><Submit busy={busy}>Add</Submit><button type="button" onClick={onDone} className="btn-outline">Cancel</button></div>
    </form>
  );
}

export default function BeneficiariesPage() {
  const { toast } = useToast();
  const policies = useApi<Policy[]>("/policies");
  const nominees = useApi<Nominee[]>("/policies/nominees");
  const [adding, setAdding] = useState<number | null>(null);
  const [confirming, setConfirming] = useState<number | null>(null);

  const error = policies.error ?? nominees.error;
  if (error) return <LoadError message={error} retry={() => [policies, nominees].forEach((r) => r.reload())} />;
  if (!policies.data || !nominees.data) return <Loading text="Loading your beneficiaries..." />;
  const current = policies.data.filter((p) => p.status === "Active" || p.status === "Pending");

  const remove = async (n: Nominee) => {
    try {
      await api(`/policies/nominees/${n.nom_id}`, { method: "DELETE" });
      toast(`${n.nominee_name} removed.`, "success");
      nominees.reload();
    } catch (e) {
      toast(errorText(e), "error");
    } finally {
      setConfirming(null);
    }
  };

  return (
    <div className="space-y-6 pb-20">
      <PageHeader back="/customer/dashboard" title="Beneficiaries" text="Choose who receives the money from each policy. Shares can total up to 100%." />
      {current.length === 0 && <Empty>You need a policy first. <Link href="/customer/policies/request" className="text-primary underline">Get a policy</Link></Empty>}
      {current.map((policy) => {
        const people = nominees.data!.filter((n) => n.policy_id === policy.policy_id);
        const left = 100 - total(people);
        return (
          <section key={policy.policy_id} className="glass-card p-6 space-y-4">
            <div className="flex items-center justify-between gap-4">
              <h2 className="text-xl font-bold">{policy.type_name} <span className="text-sm font-normal text-muted-foreground">EV-{policy.policy_id}</span></h2>
              <span className="text-sm text-muted-foreground">{total(people)}% shared out</span>
            </div>
            {people.length > 0 && (
              <ul className="divide-y divide-border">
                {people.map((n) => (
                  <li key={n.nom_id} className="py-3 flex items-center justify-between gap-3">
                    <span><span className="font-semibold">{n.nominee_name}</span> <span className="text-sm text-muted-foreground">{n.relation}, {n.share_percent}%</span></span>
                    {confirming === n.nom_id ? (
                      <span className="flex gap-2 text-sm">
                        <button onClick={() => remove(n)} className="px-3 py-1.5 rounded-md bg-destructive text-white font-medium">Remove</button>
                        <button onClick={() => setConfirming(null)} className="px-3 py-1.5 rounded-md border border-border">Keep</button>
                      </span>
                    ) : (
                      <button onClick={() => setConfirming(n.nom_id)} aria-label={`Remove ${n.nominee_name}`} className="p-2 text-destructive hover:bg-destructive/10 rounded-md"><Trash2 className="w-4 h-4" /></button>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {adding === policy.policy_id ? (
              <AddForm policy={policy} left={left} onDone={() => { setAdding(null); nominees.reload(); }} />
            ) : (
              left > 0 && <button onClick={() => setAdding(policy.policy_id)} className="btn-outline flex items-center gap-2"><Plus className="w-4 h-4" /> Add someone</button>
            )}
          </section>
        );
      })}
    </div>
  );
}

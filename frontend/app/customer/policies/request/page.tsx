"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useApi } from "@/hooks/useApi";
import { api, errorText } from "@/lib/api";
import { isoDay, money } from "@/lib/format";
import type { PolicyType } from "@/lib/types";

interface Quote {
  type_id: number;
  risk_multiplier: number;
  calculated_premium: number;
}

export default function RequestPolicyPage() {
  const { toast } = useToast();
  const router = useRouter();
  const types = useApi<PolicyType[]>("/policy-types");
  const kyc = useApi<{ kyc_status: string }>("/kyc/me");
  const [typeId, setTypeId] = useState<number | null>(null);
  const [start, setStart] = useState(() => isoDay(new Date()));
  const [years, setYears] = useState(1);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!typeId) return;
    let current = true;
    api<Quote>("/premium/calculate", { json: { type_id: typeId } })
      .then((q) => current && setQuote(q))
      .catch((e) => current && setError(errorText(e)));
    return () => {
      current = false;
    };
  }, [typeId]);

  const loadError = types.error ?? kyc.error;
  if (loadError) return <LoadError message={loadError} retry={() => [types, kyc].forEach((r) => r.reload())} />;
  if (!types.data || !kyc.data) return <Loading text="Loading plans..." />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api("/policies/requests", { json: { type_id: typeId, start_date: start, term_years: years } });
      toast("Request sent. Your agent will look at it soon.", "success");
      router.push("/customer/policies");
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  const shown = quote?.type_id === typeId ? quote : null;
  return (
    <div className="max-w-3xl mx-auto space-y-8 pb-20">
      <PageHeader back="/customer/policies" title="Get a policy" text="Choose a plan. Your agent approves it, then your cover starts once you pay." />
      {kyc.data.kyc_status !== "Verified" ? (
        <Notice tone="wait">We need to check who you are first. <Link href="/customer/profile" className="font-semibold underline">Go to your profile</Link></Notice>
      ) : (
        <form onSubmit={submit} className="glass-card p-6 md:p-8 space-y-8">
          <fieldset className="space-y-3">
            <legend className="font-semibold mb-3">Plan</legend>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {types.data.map((t) => (
                <label key={t.type_id} className={`p-4 rounded-lg border-2 cursor-pointer transition-all has-[:focus-visible]:ring-2 ring-primary/50 ${typeId === t.type_id ? "border-primary bg-primary/5" : "border-border hover:border-primary/40"}`}>
                  <input type="radio" name="plan" required className="sr-only" checked={typeId === t.type_id} onChange={() => { setError(""); setTypeId(t.type_id); }} />
                  <span className="block font-bold text-lg">{t.type_name}</span>
                  <span className="block text-sm text-muted-foreground">Up to {money(t.max_coverage)} of cover</span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Field label="Cover starts" htmlFor="start">
              <input id="start" type="date" required min={isoDay(new Date())} value={start} onChange={(e) => setStart(e.target.value)} className="form-input" />
            </Field>
            <Field label="How long for" htmlFor="years">
              <select id="years" value={years} onChange={(e) => setYears(Number(e.target.value))} className="form-input">
                {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>{y} {y === 1 ? "year" : "years"}</option>)}
              </select>
            </Field>
          </div>
          {shown && (
            <div className="rounded-lg bg-primary/5 border border-primary/20 p-5">
              <p className="text-sm text-muted-foreground">Your price</p>
              <p className="text-3xl font-bold text-primary">{money(shown.calculated_premium)}<span className="text-base font-normal text-muted-foreground"> a year</span></p>
              {shown.risk_multiplier > 1 && <p className="text-sm text-muted-foreground mt-1">This includes {Math.round((shown.risk_multiplier - 1) * 100)}% extra because of your earlier claims.</p>}
            </div>
          )}
          {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
          <Submit busy={busy} busyText="Sending..." className="w-full">Send request</Submit>
        </form>
      )}
    </div>
  );
}

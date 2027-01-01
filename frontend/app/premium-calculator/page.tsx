"use client";

import { useState } from "react";
import { Empty, Fact, Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { useApi } from "@/hooks/useApi";
import { api, errorText } from "@/lib/api";
import { money } from "@/lib/format";
import type { PolicyType } from "@/lib/types";

interface Quote { type_name: string; base_premium: number; risk_multiplier: number; calculated_premium: number }
const percent = (n: number) => `${n > 0 ? "+" : ""}${Math.round(n * 100)}%`;

export default function PremiumCalculator() {
  const { user } = useAuth();
  const { data: plans, error: loadError, reload } = useApi<PolicyType[]>("/policy-types");
  const [typeId, setTypeId] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (loadError) return <LoadError message={loadError} retry={reload} />;
  if (!plans) return <Loading text="Loading plans..." />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setQuote(await api<Quote>("/premium/calculate", { json: { type_id: Number(typeId || plans[0].type_id) } }));
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const typeRate = quote ? quote.calculated_premium / quote.base_premium / quote.risk_multiplier - 1 : 0;
  return (
    <div className="max-w-3xl mx-auto space-y-8 pb-20">
      <PageHeader title="Premium calculator" text={user?.role === "customer" ? "Your price for a year, including your claims so far." : "The yearly price for a customer with no earlier claims."} />
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <form onSubmit={submit} className="glass-card p-6 space-y-5">
          <Field label="Plan" htmlFor="plan">
            <select id="plan" value={typeId || String(plans[0]?.type_id ?? "")} onChange={(e) => { setTypeId(e.target.value); setQuote(null); }} className="form-input">
              {plans.map((p) => <option key={p.type_id} value={p.type_id}>{p.type_name}, up to {money(p.max_coverage)}</option>)}
            </select>
          </Field>
          {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
          <Submit busy={busy} busyText="Working it out..." disabled={plans.length === 0} className="w-full">See the price</Submit>
        </form>
        {quote ? (
          <div className="glass-card p-6 space-y-5">
            <div><p className="text-sm text-muted-foreground">{quote.type_name} cover for a year</p><p className="text-4xl font-bold text-primary">{money(quote.calculated_premium)}</p></div>
            <dl className="grid grid-cols-3 gap-4 text-sm">
              <Fact label="Base price">{money(quote.base_premium)}</Fact>
              <Fact label="Type of cover">{percent(typeRate)}</Fact>
              <Fact label="Earlier claims">{percent(quote.risk_multiplier - 1)}</Fact>
            </dl>
          </div>
        ) : (
          <Empty>Choose a plan to see the price and how it&apos;s worked out.</Empty>
        )}
      </div>
    </div>
  );
}

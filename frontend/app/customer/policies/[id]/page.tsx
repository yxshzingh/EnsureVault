"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Mail, Printer } from "lucide-react";
import { Badge, Empty, Fact, LoadError, Loading, PageHeader } from "@/components/ui";
import { useApi } from "@/hooks/useApi";
import { day, money } from "@/lib/format";
import type { PolicyDetail } from "@/lib/types";

export default function PolicyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: policy, error, reload } = useApi<PolicyDetail>(`/policies/${encodeURIComponent(id)}`);

  if (error) return <LoadError message={error} retry={reload} />;
  if (!policy) return <Loading text="Loading your policy..." />;
  const left = policy.max_coverage - policy.coverage_used;
  const usedPercent = (policy.coverage_used / policy.max_coverage) * 100;

  return (
    <div className="space-y-8 pb-20">
      <PageHeader
        back="/customer/policies"
        title={`${policy.type_name} policy`}
        text={`EV-${policy.policy_id}`}
        actions={
          <>
            <button onClick={() => window.print()} className="btn-outline flex items-center gap-2 print:hidden"><Printer className="w-4 h-4" /> Print</button>
            {policy.premiums_paid > 0 && policy.status !== "Cancelled" && <Link href={`/customer/claims/new?policy=${policy.policy_id}`} className="btn-primary print:hidden">Make a claim</Link>}
          </>
        }
      />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <section className="glass-card p-6 space-y-6">
            <dl className="grid grid-cols-2 md:grid-cols-3 gap-5">
              <Fact label="Status"><Badge status={policy.status}>{policy.status === "Pending" ? "Waiting for payment" : policy.status}</Badge></Fact>
              <Fact label="Starts">{day(policy.start_date)}</Fact>
              <Fact label="Ends">{day(policy.end_date)}</Fact>
              <Fact label="Yearly premium">{money(policy.premium_amount)}</Fact>
              <Fact label="Premiums paid">{policy.premiums_paid} of {policy.premiums_total}</Fact>
              <Fact label="Next payment">{policy.next_due_date ? day(policy.next_due_date) : "None"}</Fact>
            </dl>
            <div>
              <div className="flex justify-between text-sm mb-2">
                <span>{money(left)} of cover left</span>
                <span className="text-muted-foreground">out of {money(policy.max_coverage)}</span>
              </div>
              <div className="h-2 rounded-full bg-muted overflow-hidden"><div className="h-full bg-primary" style={{ width: `${100 - usedPercent}%` }} /></div>
            </div>
          </section>
          <section className="glass-card p-6 space-y-4">
            <h2 className="text-lg font-semibold">Payments</h2>
            {policy.payments.length === 0 ? (
              <Empty>No payments yet.</Empty>
            ) : (
              <ul className="divide-y divide-border text-sm">
                {policy.payments.map((p) => (
                  <li key={p.txn_id} className="py-3 flex justify-between gap-4">
                    <div>
                      <p className="font-semibold">{p.kind === "Payout" ? "Claim paid to you" : "Premium"}</p>
                      <p className="text-muted-foreground">{day(p.payment_date)}{p.card_last4 && `, card ending ${p.card_last4}`}{p.failure_reason && `. ${p.failure_reason}`}</p>
                    </div>
                    <div className="text-right"><p className="font-semibold">{money(p.amount)}</p><Badge status={p.status} /></div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
        <div className="space-y-6">
          <section className="glass-card p-6 space-y-2">
            <h2 className="text-lg font-semibold">Your agent</h2>
            <p>{policy.agent_name}</p>
            {policy.agent_email && <a href={`mailto:${policy.agent_email}`} className="flex items-center gap-2 text-sm text-primary hover:underline break-all"><Mail className="w-4 h-4 shrink-0" /> {policy.agent_email}</a>}
          </section>
          <section className="glass-card p-6 space-y-3">
            <h2 className="text-lg font-semibold">Beneficiaries</h2>
            {policy.nominees.length === 0 && <p className="text-sm text-muted-foreground">Nobody added yet.</p>}
            {policy.nominees.map((n) => (
              <p key={n.nom_id} className="flex justify-between text-sm"><span>{n.nominee_name} ({n.relation.toLowerCase()})</span><span className="font-semibold">{n.share_percent}%</span></p>
            ))}
            <Link href="/customer/beneficiaries" className="text-sm font-medium text-primary hover:underline print:hidden">Manage</Link>
          </section>
        </div>
      </div>
    </div>
  );
}

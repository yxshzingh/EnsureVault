"use client";

import { useState } from "react";
import Link from "next/link";
import { CreditCard, FileText, Plus, Users } from "lucide-react";
import PaymentDialog from "@/components/PaymentDialog";
import { Badge, Empty, LoadError, Loading, Notice, PageHeader } from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { useApi } from "@/hooks/useApi";
import { day, daysUntil, money } from "@/lib/format";
import type { Claim, Nominee, Policy } from "@/lib/types";

const canPayNow = (p: Policy) => p.next_due_date !== null && (p.status === "Pending" || daysUntil(p.next_due_date) <= 30);

export default function CustomerDashboard() {
  const { user } = useAuth();
  const policies = useApi<Policy[]>("/policies");
  const claims = useApi<Claim[]>("/claims");
  const nominees = useApi<Nominee[]>("/policies/nominees");
  const kyc = useApi<{ kyc_status: string; latest: { status: string } | null }>("/kyc/me");
  const [paying, setPaying] = useState<Policy | null>(null);

  const error = policies.error ?? claims.error ?? nominees.error ?? kyc.error;
  if (error) return <LoadError message={error} retry={() => [policies, claims, nominees, kyc].forEach((r) => r.reload())} />;
  if (!policies.data || !claims.data || !nominees.data || !kyc.data) return <Loading text="Loading your insurance..." />;

  const current = policies.data.filter((p) => p.status === "Active" || p.status === "Pending");
  const bills = current.filter((p) => p.next_due_date).sort((a, b) => a.next_due_date!.localeCompare(b.next_due_date!));
  const verified = kyc.data.kyc_status === "Verified";

  return (
    <div className="space-y-8 pb-20">
      <PageHeader
        title={`Hello, ${user?.name.split(" ")[0]}`}
        text="Here's your insurance at a glance."
        actions={
          <>
            {verified && <Link href="/customer/policies/request" className="btn-outline flex items-center gap-2"><Plus className="w-4 h-4" /> Get a policy</Link>}
            {policies.data.some((p) => p.premiums_paid > 0) && <Link href="/customer/claims/new" className="btn-primary">Make a claim</Link>}
          </>
        }
      />

      {!verified && (
        <Notice tone="wait">
          {kyc.data.latest?.status === "Pending" ? (
            "Your identity document is being checked by your agent. You can get a policy once that's done."
          ) : (
            <>
              {kyc.data.kyc_status === "Rejected" ? "Your identity document wasn't accepted. " : "First, we need to check who you are. "}
              <Link href="/customer/profile" className="font-semibold underline">Upload an identity document</Link>
            </>
          )}
        </Notice>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2 space-y-8">
          <section className="glass-card p-6 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold flex items-center gap-2"><FileText className="w-5 h-5 text-primary" /> Your policies</h2>
              <Link href="/customer/policies" className="text-sm font-medium text-primary hover:underline">See all</Link>
            </div>
            {current.length === 0 ? (
              <Empty>You have no current policies.</Empty>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {current.map((p) => (
                  <Link key={p.policy_id} href={`/customer/policies/${p.policy_id}`} className="p-5 rounded-xl border border-border hover:border-primary/40 hover:shadow-md transition-all">
                    <div className="flex justify-between items-start gap-2">
                      <h3 className="font-bold text-lg">{p.type_name}</h3>
                      <Badge status={p.status}>{p.status === "Pending" ? "Waiting for payment" : p.status}</Badge>
                    </div>
                    <p className="text-sm text-muted-foreground">Until {day(p.end_date)}</p>
                    <p className="mt-4 text-2xl font-bold">{money(p.premium_amount)}<span className="text-sm font-normal text-muted-foreground"> a year</span></p>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="glass-card p-6 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold">Recent claims</h2>
              <Link href="/customer/claims" className="text-sm font-medium text-primary hover:underline">See all</Link>
            </div>
            {claims.data.length === 0 ? (
              <Empty>You haven&apos;t made any claims.</Empty>
            ) : (
              <ul className="divide-y divide-border">
                {claims.data.slice(0, 3).map((c) => (
                  <li key={c.claim_id} className="py-3 flex items-center justify-between gap-4">
                    <div>
                      <p className="font-semibold">{c.policy_type} claim #{c.claim_id}</p>
                      <p className="text-sm text-muted-foreground">{day(c.incident_date)}</p>
                    </div>
                    <div className="text-right space-y-1">
                      <p className="font-bold">{money(c.claim_amount)}</p>
                      <Badge status={c.status} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <div className="space-y-8">
          <section className="glass-card p-6 space-y-5">
            <h2 className="text-xl font-bold flex items-center gap-2"><CreditCard className="w-5 h-5 text-primary" /> Payments</h2>
            {bills.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nothing to pay. You&apos;re up to date.</p>
            ) : (
              <ul className="space-y-4">
                {bills.map((p) => {
                  const left = daysUntil(p.next_due_date!);
                  return (
                    <li key={p.policy_id} className="space-y-2">
                      <div className="flex justify-between gap-2">
                        <span className="font-semibold">{p.type_name}</span>
                        <span className="font-bold">{money(p.premium_amount)}</span>
                      </div>
                      <p className={`text-sm ${left < 0 ? "text-destructive font-medium" : "text-muted-foreground"}`}>
                        {p.status === "Pending" ? "Pay to start your cover" : left < 0 ? `Overdue since ${day(p.next_due_date!)}` : `Due ${day(p.next_due_date!)}`}
                      </p>
                      {canPayNow(p) && <button onClick={() => setPaying(p)} className="btn-primary w-full">Pay {p.type_name.toLowerCase()} premium</button>}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="glass-card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold flex items-center gap-2"><Users className="w-5 h-5 text-primary" /> Beneficiaries</h2>
              <Link href="/customer/beneficiaries" className="text-sm font-medium text-primary hover:underline">Manage</Link>
            </div>
            {nominees.data.length === 0 ? (
              <p className="text-sm text-muted-foreground">You haven&apos;t added anyone yet.</p>
            ) : (
              <ul className="space-y-3">
                {nominees.data.map((n) => (
                  <li key={n.nom_id} className="flex justify-between text-sm">
                    <span><span className="font-semibold">{n.nominee_name}</span><span className="block text-muted-foreground">{n.relation}, {n.policy_type?.toLowerCase()} policy</span></span>
                    <span className="font-semibold">{n.share_percent}%</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>

      {paying && (
        <PaymentDialog
          policy={paying}
          onClose={() => setPaying(null)}
          onPaid={() => {
            setPaying(null);
            policies.reload();
          }}
        />
      )}
    </div>
  );
}

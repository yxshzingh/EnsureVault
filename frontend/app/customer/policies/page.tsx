"use client";

import Link from "next/link";
import { Badge, Empty, Fact, LoadError, Loading, PageHeader } from "@/components/ui";
import { useApi } from "@/hooks/useApi";
import { day, money } from "@/lib/format";
import type { Policy, PolicyRequest } from "@/lib/types";

export default function PoliciesPage() {
  const policies = useApi<Policy[]>("/policies");
  const requests = useApi<PolicyRequest[]>("/policies/requests");

  const error = policies.error ?? requests.error;
  if (error) return <LoadError message={error} retry={() => [policies, requests].forEach((r) => r.reload())} />;
  if (!policies.data || !requests.data) return <Loading text="Loading your policies..." />;
  const open = requests.data.filter((r) => r.status !== "Approved");

  return (
    <div className="space-y-8 pb-20">
      <PageHeader title="Your policies" actions={<Link href="/customer/policies/request" className="btn-primary">Get a policy</Link>} />
      {open.length > 0 && (
        <section className="glass-card p-6 space-y-3">
          <h2 className="text-lg font-semibold">Requests</h2>
          <ul className="divide-y divide-border">
            {open.map((r) => (
              <li key={r.request_id} className="py-3 flex justify-between gap-4">
                <div>
                  <p className="font-semibold">{r.type_name}, from {day(r.start_date)}</p>
                  <p className="text-sm text-muted-foreground">{r.rejection_reason ?? "Waiting for your agent"}</p>
                </div>
                <Badge status={r.status} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {policies.data.length === 0 ? (
        <Empty>You don&apos;t have any policies yet.</Empty>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {policies.data.map((p) => (
            <Link key={p.policy_id} href={`/customer/policies/${p.policy_id}`} className="glass-card p-6 space-y-4">
              <div className="flex justify-between items-start">
                <div>
                  <h2 className="font-bold text-xl">{p.type_name}</h2>
                  <p className="text-sm text-muted-foreground">EV-{p.policy_id}</p>
                </div>
                <Badge status={p.status}>{p.status === "Pending" ? "Waiting for payment" : p.status}</Badge>
              </div>
              <dl className="grid grid-cols-2 gap-4 text-sm">
                <Fact label="Starts">{day(p.start_date)}</Fact>
                <Fact label="Ends">{day(p.end_date)}</Fact>
                <Fact label="Yearly premium">{money(p.premium_amount)}</Fact>
                <Fact label="Cover">{money(p.max_coverage)}</Fact>
              </dl>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

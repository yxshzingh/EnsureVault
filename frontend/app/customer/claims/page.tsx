"use client";

import Link from "next/link";
import { Badge, Empty, LoadError, Loading, PageHeader } from "@/components/ui";
import { useApi } from "@/hooks/useApi";
import { day, money } from "@/lib/format";
import type { Claim } from "@/lib/types";

export default function ClaimsPage() {
  const { data: claims, error, reload } = useApi<Claim[]>("/claims");
  if (error) return <LoadError message={error} retry={reload} />;
  if (!claims) return <Loading text="Loading your claims..." />;

  return (
    <div className="space-y-8 pb-20">
      <PageHeader title="Your claims" actions={<Link href="/customer/claims/new" className="btn-primary">Make a claim</Link>} />
      {claims.length === 0 ? (
        <Empty>You haven&apos;t made any claims.</Empty>
      ) : (
        <ul className="space-y-4">
          {claims.map((c) => (
            <li key={c.claim_id} className="glass-card p-6 flex flex-col sm:flex-row sm:justify-between gap-4">
              <div className="space-y-1">
                <h2 className="text-lg font-semibold">{c.policy_type} claim #{c.claim_id}</h2>
                <p className="text-sm text-muted-foreground">Happened on {day(c.incident_date)}</p>
                <p className="text-sm">{c.description}</p>
                {c.rejection_reason && <p className="text-sm text-red-800"><span className="font-semibold">Why it was rejected:</span> {c.rejection_reason}</p>}
              </div>
              <div className="sm:text-right space-y-1 shrink-0">
                <p className="text-2xl font-bold">{money(c.claim_amount)}</p>
                <Badge status={c.status} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

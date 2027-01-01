"use client";

import { useState } from "react";
import { Badge, Empty, LoadError, Loading, PageHeader } from "@/components/ui";
import { useApi } from "@/hooks/useApi";
import { day, money } from "@/lib/format";
import type { Policy } from "@/lib/types";

export default function PoliciesPage() {
  const { data: policies, error, reload } = useApi<Policy[]>("/policies");
  const [status, setStatus] = useState("Active");
  const [search, setSearch] = useState("");

  if (error) return <LoadError message={error} retry={reload} />;
  if (!policies) return <Loading text="Loading policies..." />;
  const words = search.trim().toLowerCase();
  const listed = policies.filter((p) => (!status || p.status === status) && `${p.customer_name} ${p.agent_name} ${p.type_name} ev-${p.policy_id}`.toLowerCase().includes(words));

  return (
    <div className="space-y-6 pb-20">
      <PageHeader title="Policies" text={`${listed.length} shown, worth ${money(listed.reduce((sum, p) => sum + p.premium_amount, 0))} a year`} />
      <div className="flex flex-wrap gap-3">
        <input type="search" aria-label="Search" placeholder="Search by customer, agent, type or number" value={search} onChange={(e) => setSearch(e.target.value)} className="form-input !w-auto flex-1 min-w-60" />
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} className="form-input !w-auto"><option value="">Any status</option>{["Active", "Pending", "Expired", "Cancelled"].map((s) => <option key={s}>{s}</option>)}</select>
      </div>
      {listed.length === 0 ? (
        <Empty>No policies match.</Empty>
      ) : (
        <div className="glass-card p-6 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead><tr className="text-muted-foreground border-b border-border">{["Policy", "Customer", "Agent", "Ends", "Premium", "Status"].map((h) => <th key={h} className="py-2 pr-4 font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-border">
              {listed.map((p) => (
                <tr key={p.policy_id}><td className="py-3 pr-4 whitespace-nowrap"><span className="font-semibold">{p.type_name}</span> EV-{p.policy_id}</td><td className="py-3 pr-4">{p.customer_name}</td><td className="py-3 pr-4">{p.agent_name}</td><td className="py-3 pr-4 whitespace-nowrap">{day(p.end_date)}</td><td className="py-3 pr-4">{money(p.premium_amount)}</td><td className="py-3"><Badge status={p.status} /></td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

"use client";

import Link from "next/link";
import { LoadError, Loading, PageHeader } from "@/components/ui";
import { useApi } from "@/hooks/useApi";
import { money } from "@/lib/format";

interface Dashboard {
  kpis: {
    total_revenue: number;
    total_payouts: number;
    active_policies: number;
    approved_claims_count: number;
    rejected_claims_count: number;
    open_claims_count: number;
    reserve_balance: number;
  };
  leaderboard: { agent_id: number; agent_name: string; region: string; total_policies_sold: number; total_premium_value: number; total_commission_earned: number }[];
}

export default function AdminDashboard() {
  const { data, error, reload } = useApi<Dashboard>("/admin/dashboard");
  if (error) return <LoadError message={error} retry={reload} />;
  if (!data) return <Loading text="Loading company figures..." />;
  const { kpis, leaderboard } = data;
  const decided = kpis.approved_claims_count + kpis.rejected_claims_count;
  const figures = [
    { label: "Premiums received", value: money(kpis.total_revenue) },
    { label: "Claims paid", value: money(kpis.total_payouts) },
    { label: "Company reserve", value: money(kpis.reserve_balance) },
    { label: "Active policies", value: kpis.active_policies, href: "/admin/policies/active" },
    { label: "Claims waiting", value: kpis.open_claims_count },
    { label: "Claims approved", value: decided ? `${kpis.approved_claims_count} of ${decided}` : "None decided" },
  ];

  return (
    <div className="space-y-8 pb-20">
      <PageHeader
        title="Company overview"
        actions={
          <>
            <Link href="/admin/agents/create" className="btn-primary">Add an agent</Link>
            <Link href="/admin/claims-managers/create" className="btn-outline">Add a claims manager</Link>
          </>
        }
      />
      <dl className="grid grid-cols-2 lg:grid-cols-3 gap-4 md:gap-6">
        {figures.map((f) => (
          <div key={f.label} className="glass-card p-5">
            <dt className="text-sm text-muted-foreground">{f.label}</dt>
            <dd className="text-xl md:text-3xl font-bold mt-1">{f.value}</dd>
            {f.href && <Link href={f.href} className="text-sm text-primary hover:underline">See them</Link>}
          </div>
        ))}
      </dl>
      <section className="glass-card p-6 space-y-4">
        <h2 className="text-xl font-bold">Agents by yearly premiums sold</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead><tr className="text-muted-foreground border-b border-border"><th className="py-2 pr-4 font-medium">Agent</th><th className="py-2 pr-4 font-medium">Region</th><th className="py-2 pr-4 font-medium text-right">Policies</th><th className="py-2 pr-4 font-medium text-right">Premiums</th><th className="py-2 font-medium text-right">Commission</th></tr></thead>
            <tbody className="divide-y divide-border">
              {leaderboard.map((a) => (
                <tr key={a.agent_id}><td className="py-3 pr-4 font-semibold">{a.agent_name}</td><td className="py-3 pr-4">{a.region}</td><td className="py-3 pr-4 text-right">{a.total_policies_sold}</td><td className="py-3 pr-4 text-right">{money(a.total_premium_value)}</td><td className="py-3 text-right">{money(a.total_commission_earned)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

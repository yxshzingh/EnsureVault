"use client";

import { useState } from "react";
import { ExternalLink } from "lucide-react";
import NewLogin, { type CreatedLogin } from "@/components/NewLogin";
import RejectButton from "@/components/RejectButton";
import { Badge, Empty, Fact, Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useApi } from "@/hooks/useApi";
import { api, errorText, fileUrl } from "@/lib/api";
import { day, money } from "@/lib/format";
import type { KycSubmission, PolicyRequest } from "@/lib/types";

interface Agent { name: string; region: string; commission_rate: number; total_commission_earned: number }
interface Customer { customer_id: number; full_name: string; email: string; kyc_status: string }

function Onboard({ onAdded }: { onAdded: () => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<CreatedLogin | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setCreated(await api<CreatedLogin>("/agents/me/customers", { json: { name, email } }));
      setName("");
      setEmail("");
      onAdded();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="glass-card p-6 space-y-4">
      <h2 className="text-xl font-bold">Add a customer</h2>
      {created && <NewLogin login={created} />}
      <form onSubmit={submit} className="space-y-4">
        <Field label="Full name" htmlFor="new-name"><input id="new-name" required minLength={2} maxLength={100} value={name} onChange={(e) => setName(e.target.value)} className="form-input" /></Field>
        <Field label="Email" htmlFor="new-email"><input id="new-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="form-input" /></Field>
        {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
        <Submit busy={busy} busyText="Adding..." className="w-full">Create account</Submit>
      </form>
    </section>
  );
}

export default function AgentDashboard() {
  const { toast } = useToast();
  const agent = useApi<Agent>("/agents/me");
  const customers = useApi<Customer[]>("/agents/me/customers");
  const requests = useApi<PolicyRequest[]>("/policies/requests?status=Pending");
  const identities = useApi<KycSubmission[]>("/kyc/pending");
  const [busy, setBusy] = useState("");
  const all = [agent, customers, requests, identities];

  const error = all.find((r) => r.error)?.error;
  if (error) return <LoadError message={error} retry={() => all.forEach((r) => r.reload())} />;
  if (!agent.data || !customers.data || !requests.data || !identities.data) return <Loading text="Loading your customers..." />;

  const act = async (key: string, path: string, json: unknown, done: string) => {
    setBusy(key);
    try {
      await api(path, { method: "POST", json });
      toast(done, "success");
      [customers, requests, identities].forEach((r) => r.reload());
    } catch (e) {
      toast(errorText(e), "error");
    } finally {
      setBusy("");
    }
  };

  const nothing = requests.data.length + identities.data.length === 0;
  return (
    <div className="space-y-8 pb-20">
      <PageHeader
        title="Your customers"
        text={`${agent.data.name}, ${agent.data.region}`}
        actions={
          <dl className="flex gap-8 glass-card px-6 py-3">
            <Fact label="Commission rate">{agent.data.commission_rate}%</Fact>
            <Fact label="Commission earned">{money(agent.data.total_commission_earned)}</Fact>
          </dl>
        }
      />
      <section className="space-y-4">
        <h2 className="text-xl font-bold">Waiting for you</h2>
        {nothing && <Empty>Nothing needs your attention.</Empty>}
        {identities.data.map((k) => (
          <article key={`k${k.submission_id}`} className="glass-card p-5 space-y-4">
            <div className="flex flex-wrap justify-between gap-3">
              <div>
                <h3 className="font-semibold">Check {k.customer_name}&apos;s identity</h3>
                <p className="text-sm text-muted-foreground">{k.id_type}, sent {day(k.submitted_at)}</p>
              </div>
              <a href={fileUrl(`/kyc/${k.submission_id}/file`)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline">Open document <ExternalLink className="w-4 h-4" /></a>
            </div>
            <div className="flex flex-wrap gap-3">
              <button disabled={!!busy} onClick={() => act(`k${k.submission_id}`, `/kyc/${k.submission_id}/decision`, { status: "Verified" }, `${k.customer_name} is verified.`)} className="btn-success disabled:opacity-50">Verify</button>
              <RejectButton busy={!!busy} onReject={(rejection_reason) => act(`k${k.submission_id}`, `/kyc/${k.submission_id}/decision`, { status: "Rejected", rejection_reason }, "Document rejected.")} />
            </div>
          </article>
        ))}
        {requests.data.map((r) => (
          <article key={`r${r.request_id}`} className="glass-card p-5 space-y-4">
            <div>
              <h3 className="font-semibold">{r.customer_name} wants {r.type_name.toLowerCase()} cover</h3>
              <p className="text-sm text-muted-foreground">{day(r.start_date)} to {day(r.end_date)}, {money(r.premium_amount)} a year</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button disabled={!!busy} onClick={() => act(`r${r.request_id}`, `/policies/requests/${r.request_id}/approve`, undefined, "Approved. Cover starts once they pay.")} className="btn-success disabled:opacity-50">Approve</button>
              <RejectButton busy={!!busy} onReject={(rejection_reason) => act(`r${r.request_id}`, `/policies/requests/${r.request_id}/reject`, { rejection_reason }, "Request rejected.")} />
            </div>
          </article>
        ))}
      </section>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start">
        <section className="lg:col-span-2 glass-card p-6 space-y-4">
          <h2 className="text-xl font-bold">All customers</h2>
          {customers.data.length === 0 ? (
            <Empty>You have no customers yet.</Empty>
          ) : (
            <ul className="divide-y divide-border">
              {customers.data.map((c) => (
                <li key={c.customer_id} className="py-3 flex justify-between items-center gap-4">
                  <span className="min-w-0"><span className="font-semibold">{c.full_name}</span><span className="block text-sm text-muted-foreground truncate">{c.email}</span></span>
                  <Badge status={c.kyc_status}>{c.kyc_status === "Pending" ? "Not verified" : c.kyc_status}</Badge>
                </li>
              ))}
            </ul>
          )}
        </section>
        <Onboard onAdded={customers.reload} />
      </div>
    </div>
  );
}

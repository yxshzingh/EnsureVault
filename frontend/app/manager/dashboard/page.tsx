"use client";

import { useState } from "react";
import { ExternalLink, Loader2, RefreshCw } from "lucide-react";
import ReviewPanel from "@/components/ReviewPanel";
import { Badge, Empty, LoadError, Loading, Notice, PageHeader } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useApi } from "@/hooks/useApi";
import { api, errorText, fileUrl } from "@/lib/api";
import { day, fileSize, money } from "@/lib/format";
import type { Claim, ClaimDetail } from "@/lib/types";

const isOpen = (c: Claim) => c.status === "Pending" || c.status === "Under Review";

function ClaimPanel({ claimId, onChanged }: { claimId: number; onChanged: () => void }) {
  const { toast } = useToast();
  const { data: claim, error, reload } = useApi<ClaimDetail>(`/claims/${claimId}`);
  const [busy, setBusy] = useState<"" | "review" | "Approved" | "Rejected">("");
  const [text, setText] = useState("");

  if (error) return <LoadError message={error} retry={reload} />;
  if (!claim) return <Loading text="Opening the claim..." />;

  const run = async (what: "review" | "Approved" | "Rejected") => {
    setBusy(what);
    try {
      if (what === "review") await api(`/claims/${claimId}/review`, { method: "POST" });
      else {
        const words = text.trim();
        await api(`/claims/${claimId}/decision`, { json: { status: what, ...(what === "Rejected" ? { rejection_reason: words } : words ? { note: words } : {}) } });
        toast(`Claim #${claimId} ${what.toLowerCase()}.`, "success");
      }
      reload();
      onChanged();
    } catch (e) {
      toast(errorText(e), "error");
    } finally {
      setBusy("");
    }
  };

  const high = claim.review?.risk_level === "HIGH";
  const enough = text.trim().length >= 5;
  return (
    <div className="glass-card p-6 space-y-6">
      <div>
        <h2 className="text-xl font-bold">Claim #{claim.claim_id}</h2>
        <p className="text-sm text-muted-foreground">{claim.customer_name}, {claim.policy_type.toLowerCase()} policy EV-{claim.policy_id}</p>
        <p className="text-2xl font-bold mt-2">{money(claim.claim_amount)}</p>
        <p className="text-sm mt-2">{claim.description}</p>
      </div>
      <section className="space-y-2">
        <h3 className="font-semibold">Evidence</h3>
        {claim.documents.map((d) => (
          <a key={d.doc_id} href={fileUrl(`/claims/${claimId}/documents/${d.doc_id}`)} target="_blank" rel="noreferrer" className="flex items-center justify-between gap-3 p-3 rounded-lg border border-border hover:border-primary/40 text-sm">
            <span className="min-w-0"><span className="font-medium">{d.doc_type}</span><span className="block text-muted-foreground truncate">{d.original_name}, {fileSize(d.size_bytes)}</span></span>
            <ExternalLink className="w-4 h-4 shrink-0 text-primary" />
          </a>
        ))}
      </section>
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold">Automated review</h3>
          {isOpen(claim) && claim.review && (
            <button onClick={() => run("review")} disabled={!!busy} className="flex items-center gap-1.5 text-sm text-primary hover:underline disabled:opacity-50"><RefreshCw className={`w-3.5 h-3.5 ${busy === "review" ? "animate-spin" : ""}`} /> Run again</button>
          )}
        </div>
        {claim.review ? (
          <ReviewPanel review={claim.review} />
        ) : isOpen(claim) ? (
          <button onClick={() => run("review")} disabled={!!busy} className="btn-primary w-full flex justify-center items-center gap-2 disabled:opacity-50">
            {busy === "review" && <Loader2 className="w-4 h-4 animate-spin" />} {busy === "review" ? "Reading the documents..." : "Review this claim"}
          </button>
        ) : (
          <p className="text-sm text-muted-foreground">This claim was decided without one.</p>
        )}
      </section>
      {isOpen(claim) ? (
        claim.review && (
          <section className="space-y-3 pt-5 border-t border-border">
            <h3 className="font-semibold">Your decision</h3>
            {high && <Notice tone="bad">This claim is high risk, so you need to write a note to approve it.</Notice>}
            <label htmlFor="decision-text" className="text-sm block">Reason or note <span className="text-muted-foreground">(the customer sees it only if you reject)</span></label>
            <textarea id="decision-text" rows={3} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} className="form-input" />
            <div className="flex gap-3">
              <button onClick={() => run("Approved")} disabled={!!busy || (high && !enough) || (text.trim() !== "" && !enough)} className="btn-success flex-1 disabled:opacity-50">{busy === "Approved" ? "Approving..." : "Approve and pay"}</button>
              <button onClick={() => run("Rejected")} disabled={!!busy || !enough} title={enough ? undefined : "Write a reason first"} className="flex-1 rounded-md bg-destructive text-white font-semibold px-6 py-2.5 disabled:opacity-50">{busy === "Rejected" ? "Rejecting..." : "Reject"}</button>
            </div>
          </section>
        )
      ) : (
        <p className="text-sm pt-5 border-t border-border"><Badge status={claim.status} /> {claim.rejection_reason}</p>
      )}
    </div>
  );
}

export default function ClaimsManagerDashboard() {
  const { data: claims, error, reload } = useApi<Claim[]>("/claims");
  const [selected, setSelected] = useState<number | null>(null);
  const [show, setShow] = useState<"open" | "decided">("open");
  const [region, setRegion] = useState("");
  const [type, setType] = useState("");

  if (error) return <LoadError message={error} retry={reload} />;
  if (!claims) return <Loading text="Loading claims..." />;
  const open = claims.filter(isOpen);
  const regions = [...new Set(claims.map((c) => c.region))].sort();
  const listed = claims.filter((c) => isOpen(c) === (show === "open") && (!region || c.region === region) && (!type || c.policy_type === type));

  return (
    <div className="space-y-8 pb-20">
      <PageHeader title="Claims" text={`${open.length} waiting, worth ${money(open.reduce((sum, c) => sum + c.claim_amount, 0))}`} />
      <div className="flex flex-wrap gap-3">
        <select aria-label="Show" value={show} onChange={(e) => setShow(e.target.value as "open" | "decided")} className="form-input !w-auto"><option value="open">Waiting</option><option value="decided">Decided</option></select>
        <select aria-label="Region" value={region} onChange={(e) => setRegion(e.target.value)} className="form-input !w-auto"><option value="">All regions</option>{regions.map((r) => <option key={r}>{r}</option>)}</select>
        <select aria-label="Insurance type" value={type} onChange={(e) => setType(e.target.value)} className="form-input !w-auto"><option value="">All types</option>{["Health", "Car", "Home"].map((t) => <option key={t}>{t}</option>)}</select>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-8 items-start">
        <div className="lg:col-span-3 space-y-3">
          {listed.length === 0 && <Empty>{show === "open" ? "No claims are waiting." : "No claims match."}</Empty>}
          {listed.map((c) => (
            <button key={c.claim_id} onClick={() => setSelected(c.claim_id)} aria-pressed={selected === c.claim_id} className={`w-full text-left p-4 rounded-xl border bg-card flex items-center justify-between gap-4 transition-all hover:shadow-md ${selected === c.claim_id ? "border-primary ring-1 ring-primary" : "border-border"}`}>
              <span>
                <span className="font-semibold">{c.customer_name}</span>
                <span className="block text-sm text-muted-foreground">{c.policy_type} claim #{c.claim_id}, {day(c.incident_date)}</span>
              </span>
              <span className="text-right space-y-1"><span className="block font-bold">{money(c.claim_amount)}</span><Badge status={c.status} /></span>
            </button>
          ))}
        </div>
        <div className="lg:col-span-2">{selected ? <ClaimPanel key={selected} claimId={selected} onChanged={reload} /> : <Empty>Choose a claim to see its evidence and review.</Empty>}</div>
      </div>
    </div>
  );
}

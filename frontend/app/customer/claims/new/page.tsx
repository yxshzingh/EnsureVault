"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Trash2, UploadCloud } from "lucide-react";
import { Empty, Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useApi } from "@/hooks/useApi";
import { api, errorText } from "@/lib/api";
import { fileSize, isoDay, money } from "@/lib/format";
import type { Policy } from "@/lib/types";
import { claimFormSchema, fileProblem, type ClaimFormValues } from "@/lib/validators";

const DOC_TYPES = ["Medical Bill", "Medical Report", "Police Report", "Repair Estimate", "Incident Photo", "ID Proof", "Other"];
const SUGGESTED: Record<string, string> = { Health: "Medical Bill", Car: "Repair Estimate", Home: "Repair Estimate" };
const MAX_FILES = 5;

function NewClaimForm({ claimable, wanted }: { claimable: Policy[]; wanted: string | null }) {
  const { toast } = useToast();
  const router = useRouter();
  const [evidence, setEvidence] = useState<{ id: string; file: File; type: string }[]>([]);
  const [error, setError] = useState("");
  const { register, control, handleSubmit, formState: { errors, isSubmitting } } = useForm<ClaimFormValues>({
    resolver: zodResolver(claimFormSchema),
    defaultValues: {
      policy_id: claimable.some((p) => String(p.policy_id) === wanted) ? wanted! : "",
      incident_date: "",
      claim_amount: "",
      description: "",
    },
  });
  const policyId = useWatch({ control, name: "policy_id" });
  const selected = claimable.find((p) => String(p.policy_id) === policyId);

  const addFiles = (list: FileList | null) => {
    setError("");
    const chosen = Array.from(list ?? []);
    const problem = chosen.map(fileProblem).find(Boolean) ?? (evidence.length + chosen.length > MAX_FILES ? `You can add up to ${MAX_FILES} files.` : "");
    if (problem) {
      setError(problem);
      return;
    }
    setEvidence([...evidence, ...chosen.map((file) => ({ id: crypto.randomUUID(), file, type: SUGGESTED[selected?.type_name ?? ""] ?? "Other" }))]);
  };

  const submit = async (values: ClaimFormValues) => {
    setError("");
    if (evidence.length === 0) {
      setError("Add at least one document or photo.");
      return;
    }
    const form = new FormData();
    Object.entries(values).forEach(([key, value]) => form.append(key, value));
    evidence.forEach((e) => {
      form.append("doc_types", e.type);
      form.append("evidence", e.file);
    });
    try {
      const made = await api<{ claim_id: number }>("/claims", { form });
      toast(`Claim #${made.claim_id} sent. We'll show the decision on this page.`, "success");
      router.push("/customer/claims");
    } catch (e) {
      setError(errorText(e));
    }
  };

  return (
    <form onSubmit={handleSubmit(submit)} noValidate className="glass-card p-6 md:p-8 space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Field label="Policy" htmlFor="policy_id" error={errors.policy_id?.message} hint={selected && `${money(selected.max_coverage - selected.coverage_used)} of cover left`}>
          <select id="policy_id" {...register("policy_id")} className="form-input">
            <option value="">Choose a policy</option>
            {claimable.map((p) => <option key={p.policy_id} value={p.policy_id}>{p.type_name} (EV-{p.policy_id}){p.status === "Expired" ? ", ended" : ""}</option>)}
          </select>
        </Field>
        <Field label="When it happened" htmlFor="incident_date" error={errors.incident_date?.message}>
          <input id="incident_date" type="date" max={isoDay(new Date())} {...register("incident_date")} className="form-input" />
        </Field>
      </div>
      <Field label="Amount you're claiming (₹)" htmlFor="claim_amount" error={errors.claim_amount?.message}>
        <input id="claim_amount" type="number" inputMode="decimal" min="1" step="0.01" {...register("claim_amount")} className="form-input" />
      </Field>
      <Field label="What happened" htmlFor="description" error={errors.description?.message}>
        <textarea id="description" rows={4} maxLength={1000} {...register("description")} className="form-input" />
      </Field>
      <div className="space-y-3">
        <p className="text-sm font-medium">Evidence</p>
        <label className="flex flex-col items-center gap-2 p-6 border-2 border-dashed border-border rounded-xl cursor-pointer hover:border-primary/50 hover:bg-primary/5 transition-colors text-center has-[:focus-visible]:ring-2 ring-primary/50">
          <UploadCloud className="w-7 h-7 text-primary" />
          <span className="font-medium">Choose files</span>
          <span className="text-xs text-muted-foreground">PDF, PNG or JPEG, up to 5 MB each, {MAX_FILES} at most</span>
          <input type="file" multiple accept=".pdf,.png,.jpg,.jpeg" aria-label="Evidence files" className="sr-only" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
        </label>
        {evidence.map((item) => (
          <div key={item.id} className="flex flex-wrap items-center gap-3 p-3 rounded-lg border border-border">
            <span className="flex-1 min-w-40 text-sm break-all">{item.file.name} <span className="text-muted-foreground">({fileSize(item.file.size)})</span></span>
            <select aria-label={`What ${item.file.name} is`} value={item.type} onChange={(e) => setEvidence(evidence.map((x) => (x.id === item.id ? { ...x, type: e.target.value } : x)))} className="form-input !w-auto">
              {DOC_TYPES.map((t) => <option key={t}>{t}</option>)}
            </select>
            <button type="button" aria-label={`Remove ${item.file.name}`} onClick={() => setEvidence(evidence.filter((x) => x.id !== item.id))} className="p-2 text-destructive hover:bg-destructive/10 rounded-md"><Trash2 className="w-4 h-4" /></button>
          </div>
        ))}
      </div>
      {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
      <Submit busy={isSubmitting} busyText="Sending..." className="w-full">Send claim</Submit>
    </form>
  );
}

function NewClaim() {
  const wanted = useSearchParams().get("policy");
  const policies = useApi<Policy[]>("/policies");
  if (policies.error) return <LoadError message={policies.error} retry={policies.reload} />;
  if (!policies.data) return <Loading text="Loading your policies..." />;
  const claimable = policies.data.filter((p) => p.premiums_paid > 0 && p.status !== "Cancelled");

  return (
    <div className="max-w-2xl mx-auto space-y-8 pb-20">
      <PageHeader back="/customer/claims" title="Make a claim" text="Tell us what happened and add documents or photos that show it." />
      {claimable.length === 0 ? (
        <Empty>You can claim once you have a policy you&apos;ve paid for. <Link href="/customer/policies" className="text-primary underline">See your policies</Link></Empty>
      ) : (
        <NewClaimForm claimable={claimable} wanted={wanted} />
      )}
    </div>
  );
}

export default function NewClaimPage() {
  return (
    <Suspense fallback={<Loading />}>
      <NewClaim />
    </Suspense>
  );
}

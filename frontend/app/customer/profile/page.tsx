"use client";

import { useState } from "react";
import Link from "next/link";
import { Badge, Fact, Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useAuth } from "@/context/AuthContext";
import { useApi } from "@/hooks/useApi";
import { api, errorText } from "@/lib/api";
import { day } from "@/lib/format";
import { fileProblem } from "@/lib/validators";

interface Kyc {
  kyc_status: "Pending" | "Verified" | "Rejected";
  latest: { id_type: string; status: string; submitted_at: string; rejection_reason: string | null } | null;
}

export default function ProfilePage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const { data: kyc, error: loadError, reload } = useApi<Kyc>("/kyc/me");
  const [idType, setIdType] = useState("Aadhaar");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (loadError) return <LoadError message={loadError} retry={reload} />;
  if (!kyc || !user) return <Loading text="Loading your profile..." />;
  const waiting = kyc.latest?.status === "Pending";

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const problem = file ? fileProblem(file) : "Choose a file first.";
    setError(problem);
    if (problem || !file) return;
    setBusy(true);
    const form = new FormData();
    form.append("id_type", idType);
    form.append("file", file);
    try {
      await api("/kyc", { form });
      toast("Document sent to your agent for checking.", "success");
      reload();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8 pb-20">
      <PageHeader title="Your profile" />
      <section className="glass-card p-6">
        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-5">
          <Fact label="Name">{user.name}</Fact>
          <Fact label="Email"><span className="break-all">{user.email}</span></Fact>
          <Fact label="Password"><Link href="/account/password" className="text-primary hover:underline">Change</Link></Fact>
        </dl>
      </section>
      <section className="glass-card p-6 space-y-5">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-xl font-bold">Identity check</h2>
          <Badge status={kyc.kyc_status}>{kyc.kyc_status === "Pending" ? (waiting ? "Being checked" : "Not started") : kyc.kyc_status}</Badge>
        </div>
        {kyc.kyc_status === "Verified" ? (
          <p className="text-sm text-muted-foreground">You&apos;re verified, so you can get a policy and make claims.</p>
        ) : waiting ? (
          <p className="text-sm text-muted-foreground">You sent your {kyc.latest!.id_type} on {day(kyc.latest!.submitted_at)}. Your agent is checking it.</p>
        ) : (
          <>
            {kyc.latest?.rejection_reason && <Notice tone="bad"><span className="font-semibold">Your last document wasn&apos;t accepted.</span> {kyc.latest.rejection_reason}</Notice>}
            <Notice tone="wait">This is a demo, so please upload a made-up document, not your real ID.</Notice>
            <form onSubmit={submit} className="space-y-5">
              <Field label="Document" htmlFor="id_type">
                <select id="id_type" value={idType} onChange={(e) => setIdType(e.target.value)} className="form-input">
                  {["Aadhaar", "PAN", "Passport", "Voter ID", "Driving Licence"].map((t) => <option key={t}>{t}</option>)}
                </select>
              </Field>
              <Field label="File" htmlFor="file" hint="PDF, PNG or JPEG, up to 5 MB.">
                <input id="file" type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="form-input" />
              </Field>
              {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
              <Submit busy={busy} busyText="Sending...">Send for checking</Submit>
            </form>
          </>
        )}
      </section>
    </div>
  );
}

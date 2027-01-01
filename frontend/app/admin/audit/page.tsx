"use client";

import { useState } from "react";
import { Empty, LoadError, Loading, PageHeader } from "@/components/ui";
import { useApi } from "@/hooks/useApi";

interface Entry {
  audit_id: number;
  happened_at: string;
  actor_name: string;
  actor_role: string;
  action: string;
  entity: string;
  entity_id: number | null;
  detail: Record<string, string | number>;
}

const SUBJECTS = { "": "Everything", claim: "Claims", policy: "Policies and payments", policy_request: "Policy requests", kyc: "Identity checks", user: "Sign-ins" };
const words = (s: string) => s.replaceAll("_", " ");
const PAGE = 50;

export default function AuditPage() {
  const [entity, setEntity] = useState("");
  const [before, setBefore] = useState<number | null>(null);
  const query = new URLSearchParams({ limit: String(PAGE), ...(entity && { entity }), ...(before && { before: String(before) }) });
  const { data, error, reload } = useApi<Entry[]>(`/admin/audit-log?${query}`);

  return (
    <div className="space-y-6 pb-20">
      <PageHeader
        title="Activity log"
        text="Who did what, newest first. Entries can't be changed or deleted."
        actions={
          <select aria-label="Show" value={entity} onChange={(e) => { setEntity(e.target.value); setBefore(null); }} className="form-input !w-auto">
            {Object.entries(SUBJECTS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        }
      />
      {error ? (
        <LoadError message={error} retry={reload} />
      ) : !data ? (
        <Loading text="Loading activity..." />
      ) : data.length === 0 ? (
        <Empty>{before ? "That's the start of the log." : "Nothing has happened yet."}</Empty>
      ) : (
        <ol className="glass-card px-6 divide-y divide-border">
          {data.map((e) => (
            <li key={e.audit_id} className="py-4 flex flex-col sm:flex-row sm:justify-between gap-1 sm:gap-6 text-sm">
              <div>
                <p><span className="font-semibold">{e.actor_name}</span> ({words(e.actor_role)}) {words(e.action)}{e.entity_id && e.entity !== "user" ? ` #${e.entity_id}` : ""}</p>
                {Object.keys(e.detail).length > 0 && <p className="text-muted-foreground break-words">{Object.entries(e.detail).map(([k, v]) => `${words(k)}: ${v}`).join(", ")}</p>}
              </div>
              <time className="text-muted-foreground whitespace-nowrap">{e.happened_at.replace("T", " ").slice(0, 16)}</time>
            </li>
          ))}
        </ol>
      )}
      <div className="flex gap-3">
        {before && <button onClick={() => setBefore(null)} className="btn-outline">Back to newest</button>}
        {data?.length === PAGE && <button onClick={() => setBefore(data[PAGE - 1].audit_id)} className="btn-outline">Older</button>}
      </div>
    </div>
  );
}

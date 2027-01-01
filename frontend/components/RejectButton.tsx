"use client";

import { useState } from "react";

/** A Reject button that asks for the reason the other person will see. */
export default function RejectButton({ busy, onReject }: { busy: boolean; onReject: (reason: string) => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  if (!open) {
    return <button type="button" disabled={busy} onClick={() => setOpen(true)} className="btn-outline">Reject</button>;
  }
  return (
    <form
      className="flex flex-wrap gap-2 flex-1 min-w-64"
      onSubmit={(e) => {
        e.preventDefault();
        onReject(reason);
      }}
    >
      <input autoFocus required minLength={5} maxLength={500} aria-label="Reason for rejecting" placeholder="Reason, which the customer will see" value={reason} onChange={(e) => setReason(e.target.value)} className="form-input !w-auto flex-1 min-w-52" />
      <button type="submit" disabled={busy} className="px-4 py-2 rounded-md bg-destructive text-white font-semibold disabled:opacity-50">Reject</button>
      <button type="button" onClick={() => setOpen(false)} className="btn-outline">Cancel</button>
    </form>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { Field, Notice, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { api, ApiError, errorText } from "@/lib/api";
import { money } from "@/lib/format";
import type { Policy } from "@/lib/types";

const TEST_CARDS = [
  { number: "4242 4242 4242 4242", label: "Payment works" },
  { number: "4000 0000 0000 0002", label: "Card is declined" },
  { number: "4000 0000 0000 9995", label: "Not enough money" },
];

export default function PaymentDialog({ policy, onClose, onPaid }: { policy: Policy; onClose: () => void; onPaid: () => void }) {
  const { toast } = useToast();
  const dialog = useRef<HTMLDialogElement>(null);
  const [card, setCard] = useState(TEST_CARDS[0].number);
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  const pay = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/payments/premium", { json: { policy_id: policy.policy_id, card_number: card, idempotency_key: key } });
      toast(`${money(policy.premium_amount)} paid. Your ${policy.type_name.toLowerCase()} policy is up to date.`, "success");
      onPaid();
    } catch (err) {
      setError(errorText(err));
      // Keep the same key when the answer was lost, so trying again can't pay twice.
      if (err instanceof ApiError && err.status >= 400 && err.status < 500) setKey(crypto.randomUUID());
      setBusy(false);
    }
  };

  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="pay-title" className="m-auto w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-2xl backdrop:bg-black/50">
      <form onSubmit={pay} className="space-y-5">
        <div className="flex items-start justify-between">
          <div>
            <h2 id="pay-title" className="text-xl font-bold">Pay your premium</h2>
            <p className="text-sm text-muted-foreground">{policy.type_name} policy EV-{policy.policy_id}</p>
          </div>
          <button type="button" aria-label="Close" onClick={() => dialog.current?.close()} className="p-1 rounded hover:bg-muted">
            <X className="w-5 h-5" />
          </button>
        </div>
        <p className="text-3xl font-bold text-primary">{money(policy.premium_amount)}</p>
        <Notice tone="wait">This is test mode. No real money is taken, and real card numbers are refused.</Notice>
        <Field label="Test card" htmlFor="card">
          <select id="card" value={card} onChange={(e) => setCard(e.target.value)} disabled={busy} className="form-input">
            {TEST_CARDS.map((c) => (
              <option key={c.number} value={c.number}>{c.number} ({c.label.toLowerCase()})</option>
            ))}
          </select>
        </Field>
        {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
        <Submit busy={busy} busyText="Paying..." className="w-full">Pay {money(policy.premium_amount)}</Submit>
      </form>
    </dialog>
  );
}

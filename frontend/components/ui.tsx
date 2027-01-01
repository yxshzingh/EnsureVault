import Link from "next/link";
import { ReactNode } from "react";
import { AlertCircle, ArrowLeft, Loader2 } from "lucide-react";

export function Loading({ text = "Loading..." }: { text?: string }) {
  return (
    <div role="status" className="flex items-center justify-center py-24 gap-3 text-muted-foreground">
      <Loader2 className="w-6 h-6 animate-spin" />
      <span>{text}</span>
    </div>
  );
}

export function LoadError({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center py-24 gap-3 text-center">
      <AlertCircle className="w-8 h-8 text-destructive" />
      <p className="font-medium">{message}</p>
      {retry && (
        <button onClick={retry} className="btn-outline">
          Try again
        </button>
      )}
    </div>
  );
}

export function PageHeader({ title, text, back, actions }: { title: string; text?: ReactNode; back?: string; actions?: ReactNode }) {
  return (
    <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div>
        {back && (
          <Link href={back} className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline mb-2">
            <ArrowLeft className="w-4 h-4" /> Back
          </Link>
        )}
        <h1 className="text-3xl md:text-4xl font-bold tracking-tight">{title}</h1>
        {text && <p className="text-muted-foreground mt-2">{text}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
    </div>
  );
}

const TONES: Record<string, string> = {
  good: "bg-green-50 text-green-800 border-green-200",
  wait: "bg-amber-50 text-amber-800 border-amber-200",
  info: "bg-blue-50 text-blue-800 border-blue-200",
  bad: "bg-red-50 text-red-800 border-red-200",
  quiet: "bg-gray-50 text-gray-700 border-gray-200",
};
const STATUS_TONE: Record<string, string> = {
  Active: "good", Approved: "good", Verified: "good", Success: "good", LOW: "good",
  Pending: "wait", MEDIUM: "wait", "Under Review": "info",
  Rejected: "bad", Cancelled: "bad", Failed: "bad", HIGH: "bad",
};

export function Badge({ status, children }: { status: string; children?: ReactNode }) {
  return (
    <span className={`inline-block px-2.5 py-0.5 rounded-md text-xs font-semibold border whitespace-nowrap ${TONES[STATUS_TONE[status] ?? "quiet"]}`}>
      {children ?? status}
    </span>
  );
}

export function Notice({ tone = "info", children }: { tone?: "good" | "wait" | "info" | "bad"; children: ReactNode }) {
  return <div className={`rounded-lg border p-4 text-sm ${TONES[tone]}`}>{children}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="py-10 px-4 text-center text-sm text-muted-foreground border-2 border-dashed border-border rounded-xl">{children}</div>;
}

export function Field({ label, htmlFor, error, hint, children }: { label: string; htmlFor: string; error?: string; hint?: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="text-sm font-medium">{label}</label>
      {children}
      {error ? <p role="alert" className="text-xs text-destructive">{error}</p> : hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function Submit({ busy, children, busyText = "Please wait...", disabled, className = "" }: { busy: boolean; children: ReactNode; busyText?: string; disabled?: boolean; className?: string }) {
  return (
    <button type="submit" disabled={busy || disabled} className={`btn-primary flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed ${className}`}>
      {busy && <Loader2 className="w-4 h-4 animate-spin" />}
      {busy ? busyText : children}
    </button>
  );
}

export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-semibold mt-0.5">{children}</dd>
    </div>
  );
}

import { AlertTriangle, CheckCircle2, FileText } from "lucide-react";
import { Badge } from "@/components/ui";
import { money } from "@/lib/format";
import type { ClaimReview } from "@/lib/types";

const LEVEL = { LOW: "Low risk", MEDIUM: "Medium risk", HIGH: "High risk" };
const BAR = { LOW: "bg-green-600", MEDIUM: "bg-amber-500", HIGH: "bg-red-600" };
const METHOD = {
  used: "Built-in checks, plus Gemini reading the documents.",
  not_configured: "Built-in checks only. Gemini isn't set up, so photos need checking by eye.",
  unavailable: "Built-in checks only. Gemini couldn't be reached this time.",
};
const READ_BY = { text: "Text read from the file", gemini: "Read by Gemini", nobody: "Couldn't be read automatically" };

export default function ReviewPanel({ review }: { review: ClaimReview }) {
  return (
    <div className="space-y-5" data-testid="review">
      <div>
        <div className="flex items-center justify-between mb-2">
          <Badge status={review.risk_level}>{LEVEL[review.risk_level]}</Badge>
          <span className="text-sm text-muted-foreground">{review.risk_score} out of 100</span>
        </div>
        <div className="h-2 rounded-full bg-muted overflow-hidden"><div className={`h-full ${BAR[review.risk_level]}`} style={{ width: `${Math.max(review.risk_score, 2)}%` }} /></div>
      </div>
      <p className="text-sm whitespace-pre-line">{review.summary}</p>
      {review.signals.length === 0 ? (
        <p className="flex items-center gap-2 text-sm text-green-800"><CheckCircle2 className="w-4 h-4" /> Every check passed</p>
      ) : (
        <ul className="space-y-3">
          {review.signals.map((s) => (
            <li key={s.code} className="flex gap-3 text-sm">
              <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0 text-amber-600" />
              <span className="flex-1"><span className="font-semibold">{s.label}</span><span className="block text-muted-foreground">{s.detail}</span></span>
              <span className="text-muted-foreground" title="Points added to the score">+{s.points}</span>
            </li>
          ))}
        </ul>
      )}
      {review.readings.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer font-medium text-primary">What was read in each document</summary>
          <ul className="mt-3 space-y-3">
            {review.readings.map((r, i) => (
              <li key={i} className="flex gap-3">
                <FileText className="w-4 h-4 mt-0.5 shrink-0 text-muted-foreground" />
                <span>
                  <span className="font-medium">{r.doc_type}</span>
                  <span className="block text-muted-foreground">{READ_BY[r.read_by]}</span>
                  {r.read_by !== "nobody" && (
                    <span className="block text-muted-foreground">
                      {r.amounts.length ? `Amounts: ${r.amounts.map(money).join(", ")}. ` : "No amounts. "}
                      {r.names_customer ? "Names the customer." : "Doesn't name the customer."}
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      <p className="text-xs text-muted-foreground">{METHOD[review.ai_status]} This is advice. The decision is yours.</p>
    </div>
  );
}

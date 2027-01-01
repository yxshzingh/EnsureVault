export interface Policy {
  policy_id: number;
  customer_id: number;
  customer_name: string;
  type_id: number;
  type_name: string;
  max_coverage: number;
  coverage_used: number;
  agent_id: number;
  agent_name: string;
  region: string;
  start_date: string;
  end_date: string;
  status: "Active" | "Expired" | "Cancelled" | "Pending";
  premium_amount: number;
  premiums_paid: number;
  premiums_total: number;
  next_due_date: string | null;
}

export interface Payment {
  txn_id: number;
  policy_id: number;
  kind: "Premium" | "Payout";
  amount: number;
  payment_date: string;
  status: "Success" | "Failed" | "Pending";
  card_last4: string | null;
  failure_reason: string | null;
}

export interface Nominee {
  nom_id: number;
  policy_id: number;
  nominee_name: string;
  relation: string;
  share_percent: number;
  policy_type?: string;
}

export interface PolicyDetail extends Policy {
  agent_email: string | null;
  nominees: Nominee[];
  payments: Payment[];
}

export interface PolicyType {
  type_id: number;
  type_name: string;
  base_premium: number;
  max_coverage: number;
}

export interface PolicyRequest {
  request_id: number;
  customer_name: string;
  customer_email: string;
  type_name: string;
  start_date: string;
  end_date: string;
  premium_amount: number;
  status: "Pending" | "Approved" | "Rejected";
  requested_at: string;
  rejection_reason: string | null;
}

export interface Claim {
  claim_id: number;
  policy_id: number;
  customer_name: string;
  policy_type: string;
  region: string;
  incident_date: string;
  claim_amount: number;
  status: "Pending" | "Under Review" | "Approved" | "Rejected";
  description: string;
  rejection_reason: string | null;
  created_at: string;
}

export interface ClaimDocument {
  doc_id: number;
  doc_type: string;
  original_name: string;
  mime_type: string;
  size_bytes: number;
}

export interface ClaimReview {
  risk_score: number;
  risk_level: "LOW" | "MEDIUM" | "HIGH";
  summary: string;
  signals: { code: string; label: string; detail: string; points: number }[];
  readings: {
    name: string;
    doc_type: string;
    read_by: "text" | "gemini" | "nobody";
    amounts: number[];
    dates: string[];
    names_customer: boolean;
  }[];
  ai_status: "used" | "not_configured" | "unavailable";
  created_at: string;
}

export interface ClaimDetail extends Claim {
  documents: ClaimDocument[];
  review?: ClaimReview | null;
}

export interface KycSubmission {
  submission_id: number;
  customer_name: string;
  email: string;
  id_type: string;
  submitted_at: string;
  original_name: string;
}

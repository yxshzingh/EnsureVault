"use client";

import StaffForm from "@/components/StaffForm";
import { agentFormSchema } from "@/lib/validators";

export default function CreateAgent() {
  return (
    <StaffForm
      title="Add an agent"
      path="/agents"
      schema={agentFormSchema}
      fields={[
        { name: "name", label: "Full name" },
        { name: "email", label: "Email", type: "email" },
        { name: "region", label: "Region" },
        { name: "commission_rate", label: "Commission rate (%)", type: "number" },
      ]}
    />
  );
}

"use client";

import StaffForm from "@/components/StaffForm";
import { managerFormSchema } from "@/lib/validators";

export default function CreateClaimsManager() {
  return (
    <StaffForm
      title="Add a claims manager"
      path="/admin/claims-managers"
      schema={managerFormSchema}
      fields={[
        { name: "name", label: "Full name" },
        { name: "email", label: "Email", type: "email" },
        { name: "region", label: "Region" },
        { name: "specialization", label: "Works on" },
      ]}
    />
  );
}

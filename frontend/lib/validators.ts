import { z } from "zod";
import { isoDay } from "@/lib/format";

const amount = (message: string) =>
  z.string().refine((v) => Number(v) > 0 && Number(v) <= 100_000_000 && /^\d+(\.\d{1,2})?$/.test(v), message);

export const claimFormSchema = z.object({
  policy_id: z.string().min(1, "Choose a policy."),
  incident_date: z
    .string()
    .min(1, "Say when it happened.")
    .refine((v) => v <= isoDay(new Date()), "The date can't be in the future."),
  claim_amount: amount("Enter an amount above zero, with up to 2 decimal places."),
  description: z.string().trim().min(10, "Tell us a little more, in at least 10 characters.").max(1000),
});
export type ClaimFormValues = z.infer<typeof claimFormSchema>;

export const policyTypeFormSchema = z.object({
  type_name: z.enum(["Health", "Car", "Home"]),
  base_premium: amount("Enter a premium above zero."),
  max_coverage: amount("Enter a cover limit above zero."),
});
export type PolicyTypeFormValues = z.infer<typeof policyTypeFormSchema>;

const staff = {
  name: z.string().trim().min(2, "Enter their full name."),
  email: z.email("Enter a valid email address."),
  region: z.string().trim().min(2, "Enter their region."),
};

export const agentFormSchema = z.object({
  ...staff,
  commission_rate: z
    .string()
    .refine((v) => /^\d+(\.\d{1,2})?$/.test(v) && Number(v) <= 100, "Enter a rate from 0 to 100."),
});
export type AgentFormValues = z.infer<typeof agentFormSchema>;

export const managerFormSchema = z.object({
  ...staff,
  specialization: z.string().trim().min(2, "Enter what they work on."),
});
export type ManagerFormValues = z.infer<typeof managerFormSchema>;

/** A quick check before uploading. The server checks the file's contents too. */
export function fileProblem(file: File): string {
  if (!/\.(pdf|png|jpe?g)$/i.test(file.name)) return `${file.name} isn't a PDF, PNG or JPEG file.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > 5 * 1024 * 1024) return `${file.name} is larger than 5 MB.`;
  return "";
}

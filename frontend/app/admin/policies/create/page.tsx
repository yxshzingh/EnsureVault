"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Field, LoadError, Loading, Notice, PageHeader, Submit } from "@/components/ui";
import { useToast } from "@/components/Toast";
import { useApi } from "@/hooks/useApi";
import { api, errorText } from "@/lib/api";
import { money } from "@/lib/format";
import type { PolicyType } from "@/lib/types";
import { policyTypeFormSchema, type PolicyTypeFormValues } from "@/lib/validators";

export default function PlansPage() {
  const { toast } = useToast();
  const plans = useApi<PolicyType[]>("/policy-types");
  const [error, setError] = useState("");
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<PolicyTypeFormValues>({
    resolver: zodResolver(policyTypeFormSchema),
    defaultValues: { type_name: "Health", base_premium: "", max_coverage: "" },
  });

  const submit = async (values: PolicyTypeFormValues) => {
    setError("");
    try {
      await api("/policy-types", { json: values });
      toast("Plan added. Customers can ask for it now.", "success");
      reset();
      plans.reload();
    } catch (e) {
      setError(errorText(e));
    }
  };

  const remove = async (plan: PolicyType) => {
    try {
      await api(`/policy-types/${plan.type_id}`, { method: "DELETE" });
      toast("Plan deleted.", "success");
      plans.reload();
    } catch (e) {
      toast(errorText(e), "error");
    }
  };

  if (plans.error) return <LoadError message={plans.error} retry={plans.reload} />;
  if (!plans.data) return <Loading text="Loading plans..." />;
  return (
    <div className="space-y-8 pb-20">
      <PageHeader title="Insurance plans" />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start">
        <section className="lg:col-span-2 glass-card p-6 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead><tr className="text-muted-foreground border-b border-border"><th className="py-2 pr-4 font-medium">Plan</th><th className="py-2 pr-4 font-medium text-right">Base premium</th><th className="py-2 pr-4 font-medium text-right">Cover limit</th><th /></tr></thead>
            <tbody className="divide-y divide-border">
              {plans.data.map((p) => (
                <tr key={p.type_id}><td className="py-3 pr-4 font-semibold">{p.type_name}</td><td className="py-3 pr-4 text-right">{money(p.base_premium)}</td><td className="py-3 pr-4 text-right">{money(p.max_coverage)}</td><td className="py-3 text-right"><button onClick={() => remove(p)} aria-label={`Delete ${p.type_name} plan ${p.type_id}`} className="text-destructive hover:underline">Delete</button></td></tr>
              ))}
            </tbody>
          </table>
        </section>
        <form onSubmit={handleSubmit(submit)} noValidate className="glass-card p-6 space-y-5">
          <h2 className="text-lg font-semibold">Add a plan</h2>
          <Field label="Type" htmlFor="type_name">
            <select id="type_name" {...register("type_name")} className="form-input">{["Health", "Car", "Home"].map((t) => <option key={t}>{t}</option>)}</select>
          </Field>
          <Field label="Base premium a year (₹)" htmlFor="base_premium" error={errors.base_premium?.message}><input id="base_premium" type="number" step="0.01" {...register("base_premium")} className="form-input" /></Field>
          <Field label="Cover limit (₹)" htmlFor="max_coverage" error={errors.max_coverage?.message}><input id="max_coverage" type="number" step="0.01" {...register("max_coverage")} className="form-input" /></Field>
          {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
          <Submit busy={isSubmitting} className="w-full">Add plan</Submit>
        </form>
      </div>
    </div>
  );
}

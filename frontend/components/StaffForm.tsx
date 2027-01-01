"use client";

import { useState } from "react";
import { DefaultValues, FieldValues, Path, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { ZodType } from "zod";
import NewLogin, { type CreatedLogin } from "@/components/NewLogin";
import { Field, Notice, PageHeader, Submit } from "@/components/ui";
import { api, errorText } from "@/lib/api";

interface Props<T extends FieldValues> {
  title: string;
  path: string;
  schema: ZodType<T, T>;
  fields: { name: Path<T>; label: string; type?: string }[];
}

/** Creates a staff account and shows its temporary password. */
export default function StaffForm<T extends FieldValues>({ title, path, schema, fields }: Props<T>) {
  const empty = Object.fromEntries(fields.map((f) => [f.name, ""])) as DefaultValues<T>;
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<T>({ resolver: zodResolver(schema), defaultValues: empty });
  const [created, setCreated] = useState<CreatedLogin | null>(null);
  const [error, setError] = useState("");

  const submit = async (values: T) => {
    setError("");
    try {
      setCreated(await api<CreatedLogin>(path, { json: values }));
      reset(empty);
    } catch (e) {
      setError(errorText(e));
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-8 pb-20">
      <PageHeader back="/admin/dashboard" title={title} text="They'll get a temporary password to sign in with." />
      {created && <NewLogin login={created} />}
      <form onSubmit={handleSubmit(submit)} noValidate className="glass-card p-6 md:p-8 space-y-5">
        {fields.map((f) => (
          <Field key={f.name} label={f.label} htmlFor={f.name} error={errors[f.name]?.message as string | undefined}>
            <input id={f.name} type={f.type ?? "text"} step={f.type === "number" ? "0.01" : undefined} {...register(f.name)} className="form-input" />
          </Field>
        ))}
        {error && <Notice tone="bad"><span role="alert">{error}</span></Notice>}
        <Submit busy={isSubmitting} busyText="Creating..." className="w-full">Create account</Submit>
      </form>
    </div>
  );
}

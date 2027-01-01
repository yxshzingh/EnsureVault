"use client";

import { Notice } from "@/components/ui";

export interface CreatedLogin {
  email: string;
  temporary_password: string;
}

/** Shows a temporary password. It can't be looked up again, so say so. */
export default function NewLogin({ login, children }: { login: CreatedLogin; children?: React.ReactNode }) {
  return (
    <Notice tone="good">
      <p className="font-semibold">Account created. Share these sign-in details privately.</p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt>Email</dt>
        <dd className="font-mono break-all">{login.email}</dd>
        <dt>Temporary password</dt>
        <dd className="font-mono" data-testid="temporary-password">{login.temporary_password}</dd>
      </dl>
      <p className="mt-3">This password is only shown once. They&apos;ll choose their own when they first sign in.</p>
      {children}
    </Notice>
  );
}

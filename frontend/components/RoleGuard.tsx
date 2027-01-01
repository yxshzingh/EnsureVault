"use client";

import { ReactNode, useEffect } from "react";
import { useRouter } from "next/navigation";
import { homeFor, Role, useAuth } from "@/context/AuthContext";
import { Loading } from "@/components/ui";

/** Sends people to the right place. The server makes the real permission checks. */
export default function RoleGuard({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const allowed = !!user && !user.must_change_password && (!roles || roles.includes(user.role));

  useEffect(() => {
    if (loading || allowed) return;
    router.replace(user ? homeFor(user) : "/auth/login");
  }, [loading, allowed, user, router]);

  return allowed ? <>{children}</> : <Loading text="Checking your account..." />;
}

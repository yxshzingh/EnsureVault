"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogIn, LogOut, ShieldCheck } from "lucide-react";
import Chatbot from "@/components/Chatbot";
import { Role, useAuth } from "@/context/AuthContext";

const LINKS: Record<Role, { href: string; label: string }[]> = {
  customer: [
    { href: "/customer/dashboard", label: "Dashboard" },
    { href: "/customer/policies", label: "Policies" },
    { href: "/customer/claims", label: "Claims" },
    { href: "/customer/profile", label: "Profile" },
    { href: "/premium-calculator", label: "Calculator" },
  ],
  agent: [
    { href: "/agent/dashboard", label: "Customers" },
    { href: "/premium-calculator", label: "Calculator" },
  ],
  claims_manager: [{ href: "/manager/dashboard", label: "Claims" }],
  admin: [
    { href: "/admin/dashboard", label: "Dashboard" },
    { href: "/admin/policies/active", label: "Policies" },
    { href: "/admin/policies/create", label: "Plans" },
    { href: "/admin/audit", label: "Activity" },
    { href: "/premium-calculator", label: "Calculator" },
  ],
};

const ROLE_NAME: Record<Role, string> = { customer: "Customer", agent: "Agent", claims_manager: "Claims manager", admin: "Admin" };

export default function Navbar() {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const links = user && !user.must_change_password ? LINKS[user.role] : [];

  const signOut = async () => {
    await logout();
    router.push("/auth/login");
  };

  return (
    <header className="sticky top-0 z-50 w-full bg-card/95 backdrop-blur-md border-b border-border shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16 gap-4">
          <Link href="/" className="flex items-center gap-2.5 text-xl font-bold hover:text-primary transition-colors">
            <span className="bg-primary p-2 rounded-lg shadow-sm">
              <ShieldCheck className="h-5 w-5 text-white" />
            </span>
            EnsureVault
          </Link>
          {user ? (
            <div className="flex items-center gap-1 sm:gap-3 text-sm">
              <Link href="/account/password" title="Change your password" className="hidden sm:block font-medium hover:text-primary">
                {user.name} <span className="text-muted-foreground font-normal">({ROLE_NAME[user.role]})</span>
              </Link>
              <Chatbot />
              <button onClick={signOut} className="whitespace-nowrap flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium text-muted-foreground hover:text-destructive hover:bg-destructive/5 transition-colors">
                <LogOut className="hidden sm:block h-4 w-4" /> Sign out
              </button>
            </div>
          ) : (
            !loading && (
              <div className="flex items-center gap-2 text-sm">
                <Link href="/auth/register" className="hidden sm:block px-4 py-2 rounded-md border border-border font-medium hover:bg-muted transition-colors">
                  Sign up
                </Link>
                <Link href="/auth/login" className="flex items-center gap-2 px-4 py-2 rounded-md bg-primary text-primary-foreground font-semibold hover:bg-primary/90 transition-colors shadow-sm">
                  <LogIn className="h-4 w-4" /> Sign in
                </Link>
              </div>
            )
          )}
        </div>
        {links.length > 0 && (
          <nav aria-label="Main" className="flex gap-1 overflow-x-auto pb-2 -mx-1">
            {links.map((l) => {
              const here = pathname === l.href;
              return (
                <Link key={l.href} href={l.href} aria-current={here ? "page" : undefined} className={`px-3 py-1.5 rounded-md text-sm font-medium whitespace-nowrap transition-colors ${here ? "bg-primary/10 text-primary" : "text-muted-foreground hover:text-primary hover:bg-primary/5"}`}>
                  {l.label}
                </Link>
              );
            })}
          </nav>
        )}
      </div>
    </header>
  );
}

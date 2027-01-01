"use client";

import Link from "next/link";
import { FileSearch, LogIn, ScrollText, ShieldCheck, Users } from "lucide-react";
import { HOME, homeFor, useAuth } from "@/context/AuthContext";

const FEATURES = [
  { icon: FileSearch, title: "Claims reviewed in the open", text: "Every claim gets an automated check that reads the documents and explains each concern. A person always decides." },
  { icon: Users, title: "Four connected roles", text: "Customers, agents, claims managers and admins each get their own dashboard, and only see what they should." },
  { icon: ScrollText, title: "A full record", text: "Payments, approvals and decisions are written to an activity log that nobody can edit." },
];

export default function Home() {
  const { user } = useAuth();

  return (
    <div className="flex flex-col items-center py-14 space-y-14 animate-slide-up">
      <div className="text-center space-y-6 max-w-3xl">
        <h1 className="text-4xl md:text-6xl font-bold tracking-tight">
          Insurance you can <span className="text-primary">follow from start to finish</span>
        </h1>
        <p className="text-lg text-muted-foreground max-w-2xl mx-auto leading-relaxed">
          Buy a policy, pay for it, make a claim and see what happens next. EnsureVault is a demo, so the people are made up and no real money moves.
        </p>
        {user ? (
          <Link href={homeFor(user)} className="btn-primary inline-flex items-center gap-2">
            <ShieldCheck className="w-5 h-5" /> {homeFor(user) === HOME[user.role] ? "Go to your dashboard" : "Finish setting up"}
          </Link>
        ) : (
          <div className="flex flex-wrap justify-center gap-3">
            <Link href="/auth/login" className="btn-primary inline-flex items-center gap-2">
              <LogIn className="w-5 h-5" /> Try a demo account
            </Link>
            <Link href="/auth/register" className="btn-outline">Create your own</Link>
          </div>
        )}
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 w-full">
        {FEATURES.map(({ icon: Icon, title, text }) => (
          <div key={title} className="glass-card p-6 space-y-3">
            <Icon className="w-7 h-7 text-primary" />
            <h2 className="font-semibold text-lg">{title}</h2>
            <p className="text-sm text-muted-foreground">{text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

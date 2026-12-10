"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("admin@threatlens.io");
  const [password, setPassword] = useState("Admin123!");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(email, password);
      router.push("/executive");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <form
        onSubmit={submit}
        className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-8 shadow-2xl"
      >
        <div className="space-y-1 text-center">
          <p className="text-2xl font-semibold text-sky-400">◈ ThreatLens</p>
          <p className="text-sm text-slate-400">Cyber Threat Intelligence Dashboard</p>
        </div>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-300">Email</span>
          <input
            className="input"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
            autoComplete="username"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-300">Password</span>
          <input
            className="input"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            autoComplete="current-password"
          />
        </label>
        {error ? <p className="text-sm text-red-400">{error}</p> : null}
        <button type="submit" className="btn w-full" disabled={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </button>
        <div className="rounded-md border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-400">
          <p className="font-medium text-slate-300">Demo accounts (after seeding)</p>
          <p className="mt-1 font-mono">admin@threatlens.io / Admin123!</p>
          <p className="font-mono">analyst@threatlens.io / Analyst123!</p>
          <p className="font-mono">executive@threatlens.io / Executive123!</p>
        </div>
      </form>
    </div>
  );
}

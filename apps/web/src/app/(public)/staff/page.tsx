"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { readError } from "@/lib/http";

export default function StaffSetupPage() {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const password = String(data.get("password") || "");
    const confirm = String(data.get("confirm") || "");
    if (password !== confirm) {
      setError("Passwords do not match");
      return;
    }
    setBusy(true);
    setError(null);
    const response = await fetch("/api/v1/auth/staff/claim", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: String(data.get("email") || ""),
        name: String(data.get("name") || ""),
        employee_id: String(data.get("employee_id") || ""),
        password,
      }),
    });
    setBusy(false);
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    window.location.href = "/admin";
  }

  return (
    <form className="mx-auto max-w-md space-y-4 rounded-3xl border-[1.5px] border-ink bg-card p-6 shadow-[6px_6px_0_var(--ink)]" onSubmit={onSubmit}>
      <h1 className="text-3xl font-extrabold tracking-tight">Set up your staff account</h1>
      <p className="text-sm text-muted">Use the email a super administrator invited. Choose a password, and enter your name and employee ID.</p>
      <label className="block text-sm font-bold" htmlFor="staff-email">Email</label>
      <input id="staff-email" name="email" type="email" required autoComplete="email" className="field" />
      <label className="block text-sm font-bold" htmlFor="staff-name">Name</label>
      <input id="staff-name" name="name" required autoComplete="name" className="field" />
      <label className="block text-sm font-bold" htmlFor="employee-id">Employee ID</label>
      <input id="employee-id" name="employee_id" required autoComplete="off" className="field" />
      <label className="block text-sm font-bold" htmlFor="staff-password">Password</label>
      <input id="staff-password" name="password" type="password" required autoComplete="new-password" className="field" />
      <p className="text-xs text-muted">At least 8 characters, with a letter and a number.</p>
      <label className="block text-sm font-bold" htmlFor="staff-confirm">Confirm password</label>
      <input id="staff-confirm" name="confirm" type="password" required autoComplete="new-password" className="field" />
      {error ? <p className="rounded-xl border-[1.5px] border-danger bg-rose-50 px-3 py-2 text-sm font-semibold text-danger" role="alert">{error}</p> : null}
      <button className="btn btn-primary w-full py-3" disabled={busy} type="submit">Create account</button>
      <p className="text-center text-sm text-muted">
        Already set a password? <Link className="link-arrow" href="/login">Sign in</Link>
      </p>
    </form>
  );
}

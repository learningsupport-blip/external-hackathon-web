"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { readError } from "@/lib/http";

type College = { id: string; name: string };

export default function CollegesPage() {
  const router = useRouter();
  const [colleges, setColleges] = useState<College[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    const response = await fetch("/api/v1/admin/colleges");
    if (response.status === 401) {
      router.replace("/login");
      return;
    }
    if (response.status === 403) {
      router.replace("/admin");
      return;
    }
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    setColleges(await response.json());
  }

  useEffect(() => {
    void load();
  }, []);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const data = new FormData(event.currentTarget);
    const response = await fetch("/api/v1/admin/colleges", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: String(data.get("name") || "") }),
    });
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    setMessage("College added.");
    event.currentTarget.reset();
    await load();
  }

  async function remove(college: College) {
    if (!window.confirm(`Remove ${college.name} from the signup list?`)) return;
    setError(null);
    const response = await fetch(`/api/v1/admin/colleges/${college.id}`, { method: "DELETE" });
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    setMessage("College removed. Students who already chose it keep that name.");
    await load();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold">Colleges</h1>
        <p className="text-sm text-muted">These names appear when a student creates an account. Others stays available so they can type a college that is not listed.</p>
      </div>
      <form className="grid gap-3 rounded-xl border border-line bg-card p-4 sm:grid-cols-[1fr_auto]" onSubmit={add}>
        <input className="rounded-lg border border-line px-3 py-2 text-sm" name="name" placeholder="College name" required />
        <button className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white" type="submit">Add college</button>
        {message ? <p className="text-sm text-accent sm:col-span-2">{message}</p> : null}
        {error ? <p className="text-sm text-danger sm:col-span-2">{error}</p> : null}
      </form>
      <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-card">
        {colleges.map((college) => (
          <li key={college.id} className="flex items-center justify-between gap-3 px-4 py-3">
            <span className="text-sm font-medium">{college.name}</span>
            <button className="text-sm font-semibold text-danger" type="button" onClick={() => void remove(college)}>Remove</button>
          </li>
        ))}
        {colleges.length ? null : <li className="px-4 py-6 text-sm text-muted">No colleges yet.</li>}
      </ul>
    </div>
  );
}

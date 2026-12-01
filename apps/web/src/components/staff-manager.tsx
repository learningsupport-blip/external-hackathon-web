"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { readError } from "@/lib/http";

export type StaffMember = {
  id: string;
  email: string;
  name: string;
  role: string;
  employee_id: string | null;
  has_password: boolean;
};

const roles = [
  ["communicator", "Communicator"],
  ["editor", "Editor"],
  ["coordinator", "Coordinator"],
];

export function StaffManager({ staff }: { staff: StaffMember[] }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const data = new FormData(event.currentTarget);
    const response = await fetch("/api/v1/admin/staff", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: String(data.get("email") || ""),
        role: String(data.get("role") || "editor"),
      }),
    });
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    setMessage("Invitation saved. They can set a password from the staff setup page.");
    event.currentTarget.reset();
    router.refresh();
  }

  async function saveRole(id: string, role: string) {
    setError(null);
    const response = await fetch(`/api/v1/admin/staff/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role }),
    });
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    setMessage("Role updated.");
    router.refresh();
  }

  async function remove(member: StaffMember) {
    if (!window.confirm(`Delete ${member.email}?`)) return;
    setError(null);
    const response = await fetch(`/api/v1/admin/staff/${member.id}`, { method: "DELETE" });
    if (!response.ok) {
      setError(readError(await response.text()));
      return;
    }
    setMessage("Staff member deleted.");
    router.refresh();
  }

  return (
    <div className="space-y-6">
      <form className="grid gap-3 rounded-xl border border-line bg-card p-4 sm:grid-cols-4" onSubmit={invite}>
        <input className="rounded-lg border border-line px-3 py-2 text-sm sm:col-span-2" name="email" placeholder="Email" required type="email" />
        <select className="rounded-lg border border-line px-3 py-2 text-sm" name="role" defaultValue="editor">
          {roles.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <button className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white" type="submit">Invite</button>
        {message ? <p className="text-sm text-accent sm:col-span-4">{message}</p> : null}
        {error ? <p className="text-sm text-danger sm:col-span-4">{error}</p> : null}
      </form>
      <div className="overflow-x-auto rounded-xl border border-line bg-card">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-line text-muted">
            <tr>
              <th className="px-4 py-3 font-medium">Email</th>
              <th className="px-4 py-3 font-medium">Name</th>
              <th className="px-4 py-3 font-medium">Employee ID</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium"></th>
            </tr>
          </thead>
          <tbody>
            {staff.map((member) => (
              <tr key={member.id} className="border-b border-line last:border-0">
                <td className="px-4 py-3 font-medium">{member.email}</td>
                <td className="px-4 py-3 text-muted">{member.has_password ? member.name : "Waiting for setup"}</td>
                <td className="px-4 py-3 text-muted">{member.employee_id || "—"}</td>
                <td className="px-4 py-3">
                  <select
                    className="rounded-lg border border-line px-2 py-1"
                    defaultValue={member.role}
                    aria-label={`Role for ${member.email}`}
                    onChange={(event) => void saveRole(member.id, event.target.value)}
                  >
                    {roles.map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </td>
                <td className="px-4 py-3 text-right">
                  <button className="text-sm font-semibold text-danger" type="button" onClick={() => void remove(member)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {staff.length ? null : <p className="px-4 py-6 text-sm text-muted">No staff invitations yet.</p>}
      </div>
    </div>
  );
}

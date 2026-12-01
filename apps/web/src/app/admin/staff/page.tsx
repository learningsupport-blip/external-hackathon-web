import { redirect } from "next/navigation";
import { api } from "@/lib/api";
import type { User } from "@/lib/types";
import { PageHeader } from "@/components/ui/page-header";
import { StaffManager, type StaffMember } from "@/components/staff-manager";

export const dynamic = "force-dynamic";

export default async function StaffPage() {
  const me = await api<User>("/api/v1/auth/me");
  if (me.role !== "super_admin") redirect("/admin");
  const staff = await api<StaffMember[]>("/api/v1/admin/staff");
  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff"
        body="Invite a communicator, editor, or coordinator. They set their own password, name, and employee ID on the staff setup page."
      />
      <StaffManager staff={staff} />
    </div>
  );
}

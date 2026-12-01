import { api } from "@/lib/api";
import type { Category, HackathonCard, PageResult } from "@/lib/types";
import { CalendarLoader } from "@/components/calendar-loader";

export const dynamic = "force-dynamic";

export default async function CalendarPage() {
  const [categories, hackathons] = await Promise.all([
    api<Category[]>("/api/v1/categories"),
    api<PageResult<HackathonCard>>("/api/v1/hackathons?page_size=50&browse=false"),
  ]);
  return <CalendarLoader categories={categories} hackathons={hackathons.items} />;
}

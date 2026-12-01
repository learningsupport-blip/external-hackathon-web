"use client";

import dynamic from "next/dynamic";
import type { Category, HackathonCard } from "@/lib/types";
import { CalendarSkeleton } from "@/components/ui/skeleton";

const CalendarBoard = dynamic(
  () => import("@/components/calendar-board").then((mod) => mod.CalendarBoard),
  { ssr: false, loading: () => <CalendarSkeleton /> },
);

export function CalendarLoader({ categories, hackathons }: { categories: Category[]; hackathons: HackathonCard[] }) {
  return <CalendarBoard categories={categories} hackathons={hackathons} />;
}

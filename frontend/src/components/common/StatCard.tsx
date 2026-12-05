import React from "react";
import { clsx } from "clsx";

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  tone?: "sage" | "khaki" | "amber" | "rose";
}

export function StatCard({ title, value, subtitle, icon, tone = "sage" }: StatCardProps) {
  const iconBg = {
    sage: "bg-sage-100 text-sage-700",
    khaki: "bg-khaki-100 text-khaki-600",
    amber: "bg-amber-50 text-amber-700",
    rose: "bg-rose-50 text-rose-700",
  }[tone];

  return (
    <div className="card-surface p-4 flex items-start justify-between gap-3">
      <div>
        <p className="text-xs font-medium uppercase tracking-wider text-stone-500">{title}</p>
        <p className="mt-1.5 text-2xl font-semibold text-ink">{value}</p>
        {subtitle && <p className="mt-1 text-xs text-stone-500">{subtitle}</p>}
      </div>
      <div className={clsx("p-2.5 rounded-lg shrink-0", iconBg)}>{icon}</div>
    </div>
  );
}

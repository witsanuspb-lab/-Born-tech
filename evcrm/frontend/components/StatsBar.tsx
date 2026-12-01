"use client";

import { useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";
import { thb } from "@/lib/date";

type Stats = {
  renewal_rate: number | null;
  commission_booked_month: number;
  commission_booked_ytd: number;
  estimated_policies: number;
  line_quota_used?: number;
  line_quota_limit?: number;
};

export default function StatsBar({ version = 0 }: { version?: number }) {
  const [s, setS] = useState<Stats | null>(null);
  useEffect(() => {
    adminFetch<Stats>("/stats").then(setS).catch(() => {});
  }, [version]);
  if (!s) return null;
  const tiles: [string, string][] = [
    ["อัตราต่ออายุ 12 เดือน", s.renewal_rate == null ? "-" : `${Math.round(s.renewal_rate * 100)}%`],
    ["ค่าคอมเดือนนี้", thb(s.commission_booked_month)],
    ["ค่าคอมปีนี้", thb(s.commission_booked_ytd)],
    ["วันที่ยังเป็นประมาณการ", String(s.estimated_policies)],
  ];
  if (s.line_quota_limit != null)
    tiles.push(["โควตา LINE เดือนนี้", `${s.line_quota_used ?? 0} / ${s.line_quota_limit}`]);
  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
      {tiles.map(([label, value]) => (
        <div key={label} className="card p-3">
          <div className="text-xs text-slate-500">{label}</div>
          <div className="text-lg font-bold">{value}</div>
        </div>
      ))}
    </div>
  );
}

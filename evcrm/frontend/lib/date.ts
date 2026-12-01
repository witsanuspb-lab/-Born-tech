"use client";
import { useEffect, useState } from "react";

const MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."];
const KEY = "evcrm.buddhistEra";

/** Format an ISO date (yyyy-mm-dd) as "28 พ.ย. 2569" (BE) or "28 พ.ย. 2026" (CE). */
export function fmtDate(iso: string | null | undefined, be: boolean): string {
  if (!iso) return "-";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${be ? y + 543 : y}`;
}

/** Buddhist-era display toggle, remembered per browser. Default: BE on. */
export function useBuddhistEra(): [boolean, (v: boolean) => void] {
  const [be, setBe] = useState(true);
  useEffect(() => {
    try {
      const v = localStorage.getItem(KEY);
      if (v !== null) setBe(v === "1");
    } catch {}
  }, []);
  const update = (v: boolean) => {
    setBe(v);
    try {
      localStorage.setItem(KEY, v ? "1" : "0");
    } catch {}
  };
  return [be, update];
}

export const thb = (n: number | null | undefined) =>
  n == null ? "-" : new Intl.NumberFormat("th-TH", { style: "currency", currency: "THB", maximumFractionDigits: 0 }).format(n);

"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ACTIVITY_LABEL, adminFetch, fmtDateTime } from "@/lib/api";
import { useBuddhistEra } from "@/lib/date";

type Row = {
  id: number;
  full_name: string;
  phone: string | null;
  email: string | null;
  line_user_id: string | null;
  created_at: string | null;
  vehicles: number;
  last_activity: { type: string; body: string | null; created_at: string | null } | null;
};

export default function CustomersPage() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [q, setQ] = useState("");
  const [err, setErr] = useState("");
  const [be] = useBuddhistEra();

  const load = useCallback((query: string) => {
    adminFetch<Row[]>(`/customers?limit=200${query ? `&q=${encodeURIComponent(query)}` : ""}`)
      .then((r) => { setRows(r); setErr(""); })
      .catch((e) => setErr(String(e.message || e)));
  }, []);
  useEffect(() => load(""), [load]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold">ลูกค้า</h1>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            load(q.trim());
          }}
        >
          <input
            className="input w-56"
            placeholder="ค้นหาชื่อ เบอร์ ทะเบียน"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="ค้นหาลูกค้า"
          />
          <button className="btn-ghost">ค้นหา</button>
        </form>
      </div>
      <p className="text-sm text-slate-600">
        ลูกค้าใหม่ล่าสุดอยู่บนสุด — คนที่ขอทดลองขับจากหน้าเว็บจะอยู่ที่นี่หลังกด "ยืนยันเป็นลูกค้า" ในหน้านำเข้าข้อมูล
      </p>
      {err && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{err}</p>}
      {rows === null && !err && <p className="text-slate-500">กำลังโหลด…</p>}
      {rows?.length === 0 && (
        <div className="card text-slate-600">
          {q ? "ไม่พบลูกค้าที่ตรงกับคำค้น" : (
            <>ยังไม่มีลูกค้า — ข้อมูลจากฟอร์มหน้าเว็บจะรออยู่ที่ <Link className="text-brand underline" href="/admin/import">นำเข้าข้อมูล</Link></>
          )}
        </div>
      )}
      <ul className="space-y-2">
        {rows?.map((r) => (
          <li key={r.id}>
            <Link href={`/admin/customers/${r.id}`} className="card flex flex-wrap items-start justify-between gap-3 hover:border-brand">
              <div className="min-w-0">
                <div className="font-semibold">
                  {r.full_name}
                  {r.line_user_id && <span className="ml-2 rounded bg-green-600 px-1.5 text-xs text-white">LINE</span>}
                  {r.vehicles > 0 && <span className="ml-2 rounded bg-slate-200 px-1.5 text-xs">รถ {r.vehicles} คัน</span>}
                </div>
                <div className="text-sm text-slate-600">{[r.phone, r.email].filter(Boolean).join(" · ") || "ไม่มีเบอร์"}</div>
                {r.last_activity && (
                  <div className="mt-1 text-sm">
                    <span className="rounded bg-brand-light px-1.5 text-xs text-brand-dark">
                      {ACTIVITY_LABEL[r.last_activity.type] || r.last_activity.type}
                    </span>{" "}
                    <span className="text-slate-700">{r.last_activity.body}</span>
                  </div>
                )}
              </div>
              <div className="text-xs text-slate-500">{fmtDateTime(r.last_activity?.created_at || r.created_at, be)}</div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

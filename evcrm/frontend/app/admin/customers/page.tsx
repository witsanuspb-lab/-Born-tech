"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { StageBadge } from "@/components/admin/StagePicker";
import { ACTIVITY_LABEL, STAGES, adminFetch, fmtDateTime, type Stage } from "@/lib/api";
import { useBuddhistEra } from "@/lib/date";

type Counts = Record<Stage | "all", number>;
const TABS: { value: Stage | "all"; label: string }[] = [{ value: "all", label: "ทั้งหมด" }, ...STAGES];

type Row = {
  id: number;
  full_name: string;
  phone: string | null;
  email: string | null;
  line_user_id: string | null;
  stage: Stage;
  created_at: string | null;
  vehicles: number;
  last_activity: { type: string; body: string | null; created_at: string | null } | null;
};

export default function CustomersPage() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [tab, setTab] = useState<Stage | "all" | null>(null); // null until the URL is read
  const [counts, setCounts] = useState<Counts | null>(null);
  const [err, setErr] = useState("");
  const [be] = useBuddhistEra();

  // open on the tab in the URL (?stage=booked) so a link can point at one group
  useEffect(() => {
    const s = new URLSearchParams(window.location.search).get("stage");
    setTab(s && TABS.some((t) => t.value === s) ? (s as Stage) : "all");
  }, []);

  const seq = useRef(0); // only the latest request may fill the list (switching tabs fast)
  const load = useCallback((text: string, stage: Stage | "all") => {
    const mine = ++seq.current;
    const p = new URLSearchParams({ limit: "200" });
    if (text) p.set("q", text);
    if (stage !== "all") p.set("stage", stage);
    setRows(null);
    adminFetch<Row[]>(`/customers?${p}`)
      .then((r) => { if (mine === seq.current) { setRows(r); setErr(""); } })
      .catch((e) => mine === seq.current && setErr(String(e.message || e)));
    adminFetch<Counts>("/customers/counts").then(setCounts).catch(() => {});
  }, []);
  useEffect(() => { if (tab) load(query, tab); }, [load, query, tab]);

  const pick = (t: Stage | "all") => {
    setTab(t);
    const url = new URL(window.location.href);
    if (t === "all") url.searchParams.delete("stage");
    else url.searchParams.set("stage", t);
    window.history.replaceState(null, "", url);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold">ลูกค้า</h1>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setQuery(q.trim());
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
      <div role="tablist" aria-label="กลุ่มลูกค้า" className="flex flex-wrap gap-2">
        {TABS.map((t) => {
          const on = t.value === tab;
          return (
            <button
              key={t.value}
              role="tab"
              aria-selected={on}
              onClick={() => pick(t.value)}
              className={`rounded-full border px-4 py-1.5 text-sm font-medium transition ${
                on ? "border-brand bg-brand text-white" : "border-slate-300 bg-white text-slate-700 hover:border-brand"
              }`}
            >
              {t.label}
              <span className={`ml-2 rounded-full px-1.5 text-xs ${on ? "bg-white/20" : "bg-slate-100 text-slate-600"}`}>
                {counts ? counts[t.value] : "–"}
              </span>
            </button>
          );
        })}
      </div>
      <p className="text-sm text-slate-600">
        {tab === "all"
          ? "ลูกค้าล่าสุดอยู่บนสุด — คนที่ขอทดลองขับจากหน้าเว็บจะมาอยู่ที่นี่หลังกดยืนยันในหน้านำเข้าข้อมูล"
          : STAGES.find((s) => s.value === tab)?.hint}
      </p>
      {err && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{err}</p>}
      {rows === null && !err && <p className="text-slate-500">กำลังโหลด…</p>}
      {rows?.length === 0 && (
        <div className="card text-slate-600">
          {query ? "ไม่พบลูกค้าที่ตรงกับคำค้น" : tab !== "all" ? `ยังไม่มี${STAGES.find((s) => s.value === tab)?.label}` : (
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
                  <span className="mr-2">{r.full_name}</span>
                  <StageBadge stage={r.stage} />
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

"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { adminFetch, KIND_LABEL, TIER_LABEL } from "@/lib/api";
import { fmtDate, thb, useBuddhistEra } from "@/lib/date";
import StatsBar from "@/components/StatsBar";

type Item = {
  policy_id: number;
  kind: string;
  tier: string | null;
  insurer: string | null;
  premium: number | null;
  end_date: string;
  days_left: number;
  bucket: string;
  is_estimated: boolean;
  customer_id: number;
  vehicle_id: number;
  full_name: string;
  phone: string | null;
  line_linked: boolean;
  model: string | null;
  plate: string | null;
  last_reminder: string | null;
};

const GROUPS: { key: string; label: string; tone: string }[] = [
  { key: "overdue", label: "เลยกำหนดแล้ว", tone: "border-red-300 bg-red-50" },
  { key: "D-7", label: "ภายใน 7 วัน", tone: "border-orange-300 bg-orange-50" },
  { key: "D-14", label: "ภายใน 14 วัน", tone: "border-amber-300 bg-amber-50" },
  { key: "D-30", label: "ภายใน 30 วัน", tone: "border-sky-300 bg-sky-50" },
  { key: "D-60", label: "ภายใน 60 วัน", tone: "border-slate-300 bg-white" },
];

export default function ExpiringPage() {
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState("");
  const [be, setBe] = useBuddhistEra();
  const [version, setVersion] = useState(0);

  const load = useCallback(() => {
    setVersion((v) => v + 1);
    adminFetch<Item[]>("/expiring?days=60")
      .then(setItems)
      .catch((e) => setError(String(e.message || e)));
  }, []);
  useEffect(load, [load]);

  // bucket -> one entry per vehicle (one phone call covers every item due on that car)
  const grouped = useMemo(() => {
    const g: Record<string, Item[][]> = {};
    for (const i of items || []) {
      const cars = (g[i.bucket] ||= []);
      const car = cars.find((c) => c[0].vehicle_id === i.vehicle_id);
      if (car) car.push(i);
      else cars.push([i]);
    }
    return g;
  }, [items]);

  return (
    <div className="space-y-4">
      <StatsBar version={version} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold">รายการใกล้ครบกำหนด</h1>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={be} onChange={(e) => setBe(e.target.checked)} />
          แสดงปี พ.ศ.
        </label>
      </div>
      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {items === null && !error && <p className="text-slate-500">กำลังโหลด…</p>}
      {items?.length === 0 && <p className="card text-slate-500">ไม่มีรายการใกล้ครบกำหนดใน 60 วัน</p>}

      {GROUPS.map(({ key, label, tone }) =>
        grouped[key]?.length ? (
          <section key={key}>
            <h2 className="mb-2 text-sm font-semibold text-slate-600">
              {label} <span className="text-slate-400">({grouped[key].length})</span>
            </h2>
            <ul className="space-y-2">
              {grouped[key].map((car) => (
                <CarCard key={car[0].vehicle_id} items={car} be={be} tone={tone} onChanged={load} />
              ))}
            </ul>
          </section>
        ) : null,
      )}
    </div>
  );
}

function CarCard({ items, be, tone, onChanged }: { items: Item[]; be: boolean; tone: string; onChanged: () => void }) {
  const c = items[0];
  return (
    <li className={`rounded-xl border p-3 ${tone}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="font-semibold">
            {c.full_name}
            {c.line_linked && <span className="ml-2 rounded bg-green-600 px-1.5 text-xs text-white">LINE</span>}
          </div>
          <div className="text-sm text-slate-600">
            {c.model || "-"} · {c.plate || "ไม่มีทะเบียน"}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {!c.line_linked && <HandoverCode customerId={c.customer_id} />}
          {c.phone && (
            <a className="btn-primary" href={`tel:${c.phone}`}>
              โทร {c.phone}
            </a>
          )}
        </div>
      </div>
      <ul className="mt-2 divide-y divide-slate-200 border-t border-slate-200">
        {items.map((it) => (
          <Row key={it.policy_id} it={it} be={be} onChanged={onChanged} />
        ))}
      </ul>
    </li>
  );
}

function Row({ it, be, onChanged }: { it: Item; be: boolean; onChanged: () => void }) {
  const [mode, setMode] = useState<"" | "date" | "renew" | "lost">("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [date, setDate] = useState(it.end_date);
  const [premium, setPremium] = useState(it.premium?.toString() || "");
  const [commission, setCommission] = useState("");
  const [reason, setReason] = useState("");

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setErr("");
    try {
      await fn();
      setMode("");
      onChanged();
    } catch (e) {
      setErr(String((e as Error).message || e));
    } finally {
      setBusy(false);
    }
  }

  const num = (s: string) => (s.trim() === "" ? null : Number(s.replace(/,/g, "")));

  return (
    <li className="py-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-sm font-medium">
            {KIND_LABEL[it.kind] || it.kind}
            {it.tier ? ` ${TIER_LABEL[it.tier]}` : ""}
            <span className="font-normal text-slate-600">
              {it.insurer ? ` · ${it.insurer}` : ""}
              {it.premium ? ` · ${thb(it.premium)}` : ""}
            </span>
          </div>
          <div className="text-sm">
            ครบ <b>{fmtDate(it.end_date, be)}</b>{" "}
            <span className={it.days_left < 0 ? "text-red-700" : "text-slate-600"}>
              ({it.days_left < 0 ? `เลยมา ${-it.days_left} วัน` : it.days_left === 0 ? "วันนี้" : `อีก ${it.days_left} วัน`})
            </span>
            {it.is_estimated && (
              <span className="ml-2 rounded bg-yellow-200 px-1.5 text-xs" title="คำนวณจากวันจดทะเบียน ยังไม่ได้ยืนยัน">
                วันที่ประมาณการ
              </span>
            )}
            {it.last_reminder && <span className="ml-2 text-xs text-slate-500">เตือนล่าสุด {it.last_reminder}</span>}
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button className="btn-ghost px-2 py-1" onClick={() => setMode(mode === "date" ? "" : "date")}>แก้วันที่</button>
          <button className="btn-ghost px-2 py-1" onClick={() => setMode(mode === "renew" ? "" : "renew")}>ต่อแล้ว</button>
          <button className="btn-ghost px-2 py-1" onClick={() => setMode(mode === "lost" ? "" : "lost")}>ไม่ต่อ</button>
        </div>
      </div>

      {mode === "date" && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => adminFetch(`/policies/${it.policy_id}`, { method: "PATCH", body: JSON.stringify({ end_date: date }) }));
          }}
        >
          <input type="date" className="input w-auto" value={date} onChange={(e) => setDate(e.target.value)} required />
          <span className="text-sm text-slate-500">({fmtDate(date, be)})</span>
          <button className="btn-primary" disabled={busy}>บันทึกวันที่ที่ยืนยันแล้ว</button>
        </form>
      )}

      {mode === "renew" && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() =>
              adminFetch(`/policies/${it.policy_id}/renew`, {
                method: "POST",
                body: JSON.stringify({ premium: num(premium), commission: num(commission) }),
              }),
            );
          }}
        >
          <input className="input w-32" inputMode="decimal" placeholder="เบี้ย" value={premium} onChange={(e) => setPremium(e.target.value)} />
          <input className="input w-32" inputMode="decimal" placeholder="ค่าคอม" value={commission} onChange={(e) => setCommission(e.target.value)} />
          <button className="btn-primary" disabled={busy}>ยืนยันต่ออายุ 1 ปี</button>
        </form>
      )}

      {mode === "lost" && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => adminFetch(`/policies/${it.policy_id}/lost`, { method: "POST", body: JSON.stringify({ reason }) }));
          }}
        >
          <select className="input w-auto" value={reason} onChange={(e) => setReason(e.target.value)} required>
            <option value="">เลือกเหตุผล…</option>
            <option>ต่อกับที่อื่นแล้ว (ราคาถูกกว่า)</option>
            <option>ต่อผ่านธนาคาร/ไฟแนนซ์</option>
            <option>ขายรถแล้ว</option>
            <option>ติดต่อไม่ได้</option>
            <option>อื่น ๆ</option>
          </select>
          <button className="btn-primary" disabled={busy}>บันทึก</button>
        </form>
      )}
      {err && <p className="mt-2 text-sm text-red-700">{err}</p>}
    </li>
  );
}

/** Staff-side OTP: customer scans the QR, opens LIFF, types this code. */
function HandoverCode({ customerId }: { customerId: number }) {
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  if (code)
    return (
      <span className="btn border border-brand bg-white font-mono text-lg tracking-widest" title="ใช้ได้ 10 นาที">
        {code}
      </span>
    );
  return (
    <button
      className="btn-ghost"
      title={err || "ออกรหัสให้ลูกค้าใช้ลงทะเบียน LINE ที่หน้าร้าน"}
      onClick={() =>
        adminFetch<{ code: string }>(`/customers/${customerId}/handover-code`, { method: "POST" })
          .then((r) => setCode(r.code))
          .catch((e) => setErr(String(e.message)))
      }
    >
      รหัส LINE
    </button>
  );
}

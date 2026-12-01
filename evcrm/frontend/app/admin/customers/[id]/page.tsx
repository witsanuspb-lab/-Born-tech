"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { StageBadge, StagePicker } from "@/components/admin/StagePicker";
import { ACTIVITY_LABEL, KIND_LABEL, STAGE_OF, TIER_LABEL, adminFetch, fmtDateTime, type Stage } from "@/lib/api";
import { fmtDate, thb, useBuddhistEra } from "@/lib/date";

type Policy = { id: number; kind: string; tier: string | null; insurer: string | null; end_date: string; status: string; is_estimated: boolean; premium: number | null };
type Vehicle = { id: number; model: string | null; plate: string | null; vin: string | null; registered_on: string | null; policies: Policy[] };
type Detail = {
  id: number; full_name: string; phone: string | null; email: string | null; line_user_id: string | null;
  address: string | null; note: string | null; created_at: string | null; stage: Stage;
  vehicles: Vehicle[];
  consents: { purpose: string; granted: boolean; text_version: string; granted_at: string | null; channel: string | null }[];
  interactions: { id: number; type: string; body: string | null; created_at: string | null; actor: string | null }[];
};

const STATUS_LABEL: Record<string, string> = { active: "ใช้งาน", renewed: "ต่อแล้ว", lapsed: "หมดอายุ", lost: "ไม่ต่อ" };

export default function CustomerDetail() {
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<Detail | null>(null);
  const [err, setErr] = useState("");
  const [be] = useBuddhistEra();
  const [note, setNote] = useState("");
  const [car, setCar] = useState({ model: "", plate: "", registered_on: "" });
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState<Stage>("new");
  const [stageNote, setStageNote] = useState("");

  const load = useCallback(() => {
    adminFetch<Detail>(`/customers/${id}`)
      .then((d) => { setC(d); setStage(d.stage); })
      .catch((e) => setErr(String(e.message || e)));
  }, [id]);
  useEffect(load, [load]);

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setErr("");
    try {
      await fn();
      load();
    } catch (e) {
      setErr(String((e as Error).message || e));
    } finally {
      setBusy(false);
    }
  }

  if (err && !c) return <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{err}</p>;
  if (!c) return <p className="text-slate-500">กำลังโหลด…</p>;

  const consent = (purpose: string) => {
    const x = c.consents.filter((k) => k.purpose === purpose).sort((a, b) => (b.granted_at || "").localeCompare(a.granted_at || ""))[0];
    return x ? (x.granted ? "ยินยอม" : "ไม่ยินยอม") : "ยังไม่ได้ถาม";
  };

  return (
    <div className="space-y-4">
      <Link href="/admin/customers" className="text-sm text-brand">← ลูกค้าทั้งหมด</Link>

      <div className="card space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">
              <span className="mr-2">{c.full_name}</span>
              <span className="align-middle"><StageBadge stage={c.stage} /></span>
              {c.line_user_id && <span className="ml-2 rounded bg-green-600 px-1.5 align-middle text-xs text-white">LINE</span>}
            </h1>
            <p className="text-sm text-slate-600">ลงทะเบียน {fmtDateTime(c.created_at, be)}</p>
          </div>
          {c.phone && <a className="btn-primary" href={`tel:${c.phone}`}>โทร {c.phone}</a>}
        </div>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-slate-500">อีเมล</dt><dd>{c.email || "-"}</dd></div>
          <div><dt className="text-slate-500">ที่อยู่</dt><dd>{c.address || "-"}</dd></div>
          <div><dt className="text-slate-500">ยินยอมให้ติดต่อเรื่องบริการ</dt><dd>{consent("service")}</dd></div>
          <div><dt className="text-slate-500">ยินยอมรับข่าวสาร/เสนอประกัน</dt><dd>{consent("marketing")}</dd></div>
        </dl>
      </div>

      <section className="card space-y-3">
        <h2 className="font-semibold">กลุ่มลูกค้า</h2>
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() =>
              adminFetch(`/customers/${c.id}/stage`, {
                method: "POST",
                body: JSON.stringify({ stage, note: stageNote.trim() || null }),
              }).then(() => setStageNote("")),
            );
          }}
        >
          <StagePicker value={stage} onChange={setStage} disabled={busy} />
          <div className="flex gap-2">
            <input
              className="input"
              placeholder={stage === "booked" ? "รายละเอียดการจอง เช่น ZEEKR 009 สีดำ มัดจำ 50,000 รับรถ ม.ค." : "หมายเหตุ (ไม่บังคับ)"}
              value={stageNote}
              maxLength={500}
              onChange={(e) => setStageNote(e.target.value)}
              aria-label="หมายเหตุการเปลี่ยนกลุ่ม"
            />
            <button className="btn-primary shrink-0" disabled={busy || (stage === c.stage && !stageNote.trim())}>
              {stage === c.stage ? "บันทึก" : `ย้ายเป็น${STAGE_OF[stage].label}`}
            </button>
          </div>
          {stage === "existing" && c.stage !== "existing" && c.vehicles.length === 0 && (
            <p className="text-xs text-slate-500">เพิ่มรถด้านล่างด้วย เพื่อให้ระบบเตือนต่อ พ.ร.บ. / ภาษี / ประกัน</p>
          )}
        </form>
      </section>

      <section className="card space-y-3">
        <h2 className="font-semibold">ประวัติการติดต่อ</h2>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!note.trim()) return;
            run(() => adminFetch(`/customers/${c.id}/interactions`, { method: "POST", body: JSON.stringify({ type: "note", body: note.trim() }) }).then(() => setNote("")));
          }}
        >
          <input className="input" placeholder="บันทึกการโทร เช่น นัดลองขับเสาร์นี้ 10 โมง" value={note} onChange={(e) => setNote(e.target.value)} aria-label="บันทึก" />
          <button className="btn-primary shrink-0" disabled={busy || !note.trim()}>บันทึก</button>
        </form>
        {c.interactions.length === 0 ? (
          <p className="text-sm text-slate-500">ยังไม่มีประวัติ</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {c.interactions.map((i) => (
              <li key={i.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
                <div className="min-w-0">
                  <span className="rounded bg-brand-light px-1.5 text-xs text-brand-dark">{ACTIVITY_LABEL[i.type] || i.type}</span>{" "}
                  <span>{i.body}</span>
                </div>
                <span className="text-xs text-slate-500">{fmtDateTime(i.created_at, be)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card space-y-3">
        <h2 className="font-semibold">รถและกรมธรรม์</h2>
        {c.vehicles.length === 0 && <p className="text-sm text-slate-500">ยังไม่มีรถ — เพิ่มเมื่อลูกค้ารับรถ ระบบจะย้ายเป็นลูกค้าเก่า และคำนวณวันครบ พ.ร.บ. และภาษีจากวันจดทะเบียนให้</p>}
        {c.vehicles.map((v) => (
          <div key={v.id} className="rounded-lg border border-slate-200 p-3">
            <div className="font-medium">{v.model || "-"} · {v.plate || "ไม่มีทะเบียน"}</div>
            <div className="text-xs text-slate-500">จดทะเบียน {fmtDate(v.registered_on, be)}{v.vin ? ` · VIN ${v.vin}` : ""}</div>
            <ul className="mt-2 space-y-1 text-sm">
              {v.policies.map((p) => (
                <li key={p.id}>
                  {KIND_LABEL[p.kind] || p.kind}{p.tier ? ` ${TIER_LABEL[p.tier]}` : ""} · ครบ {fmtDate(p.end_date, be)}
                  {p.is_estimated && <span className="ml-1 rounded bg-yellow-200 px-1 text-xs">ประมาณการ</span>}
                  <span className="ml-1 text-slate-500">({STATUS_LABEL[p.status] || p.status}{p.insurer ? ` · ${p.insurer}` : ""}{p.premium ? ` · ${thb(p.premium)}` : ""})</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
        <form
          className="grid gap-2 sm:grid-cols-4"
          onSubmit={(e) => {
            e.preventDefault();
            run(() =>
              adminFetch(`/vehicles`, {
                method: "POST",
                body: JSON.stringify({ customer_id: c.id, model: car.model || null, plate: car.plate || null, registered_on: car.registered_on || null }),
              }).then(() => setCar({ model: "", plate: "", registered_on: "" })),
            );
          }}
        >
          <select className="input" value={car.model} onChange={(e) => setCar({ ...car, model: e.target.value })} aria-label="รุ่นรถ">
            <option value="">รุ่นรถ…</option>
            <option>ZEEKR 009</option>
            <option>ZEEKR X</option>
            <option>ZEEKR 7X</option>
          </select>
          <input className="input" placeholder="ทะเบียน" value={car.plate} onChange={(e) => setCar({ ...car, plate: e.target.value })} aria-label="ทะเบียน" />
          <input className="input" type="date" value={car.registered_on} onChange={(e) => setCar({ ...car, registered_on: e.target.value })} aria-label="วันจดทะเบียน" title="วันจดทะเบียน" />
          <button className="btn-primary" disabled={busy || !car.model}>เพิ่มรถ</button>
        </form>
      </section>

      {err && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{err}</p>}
    </div>
  );
}

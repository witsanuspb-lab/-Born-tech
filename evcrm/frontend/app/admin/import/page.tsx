"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { StagePicker } from "@/components/admin/StagePicker";
import { STAGE_OF, adminFetch, type Stage } from "@/lib/api";

type Lead = {
  id: number;
  blob: Record<string, unknown>;
  source: string | null;
  suggested: Record<string, string>;
};

export default function ImportPage() {
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  const [leads, setLeads] = useState<Lead[]>([]);
  const [done, setDone] = useState<{ id: number; name: string; stage: Stage } | null>(null);

  const load = useCallback(() => {
    adminFetch<Lead[]>("/leads_raw").then(setLeads).catch((e) => setMsg(String(e.message)));
  }, []);
  useEffect(load, [load]);

  async function doImport(e: React.FormEvent) {
    e.preventDefault();
    const r = await adminFetch<{ imported: number }>("/leads_raw/import", {
      method: "POST",
      body: JSON.stringify({ text, source: "paste" }),
    });
    setMsg(`นำเข้า ${r.imported} แถว`);
    setText("");
    load();
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">นำเข้าข้อมูลลูกค้าเดิม</h1>
      <form onSubmit={doImport} className="card space-y-2">
        <p className="text-sm text-slate-600">
          คัดลอกแถวจาก Google Sheet / Excel (รวมแถวหัวตาราง) แล้ววางที่นี่ ข้อมูลจะเข้าพักไว้ก่อนโดยไม่ตรวจสอบ
          จากนั้นค่อยตรวจและยืนยันทีละแถวด้านล่าง
        </p>
        <textarea
          className="input h-40 font-mono"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={"ชื่อ\tเบอร์โทร\tรุ่นรถ\tทะเบียน\tวันจดทะเบียน\nสมชาย ใจดี\t0812345678\tAtto 3\t1กข 1234\t15/03/2567"}
        />
        <div className="flex items-center gap-3">
          <button className="btn-primary" disabled={!text.trim()}>นำเข้า</button>
          {msg && <span className="text-sm text-slate-600">{msg}</span>}
        </div>
      </form>

      {done && (
        <p className="rounded-lg bg-green-50 p-3 text-sm text-green-800">
          บันทึก <b>{done.name}</b> เป็น<b>{STAGE_OF[done.stage].label}</b>แล้ว —{" "}
          <Link className="underline" href={`/admin/customers/${done.id}`}>เปิดข้อมูลลูกค้า</Link>
          {" · "}
          <Link className="underline" href={`/admin/customers?stage=${done.stage}`}>ดู{STAGE_OF[done.stage].label}ทั้งหมด</Link>
        </p>
      )}

      <h2 className="font-semibold">รอตรวจ ({leads.length})</h2>
      <ul className="space-y-3">
        {leads.map((l) => (
          <PromoteCard
            key={l.id}
            lead={l}
            onDone={(c) => {
              if (c) setDone(c);
              load();
            }}
          />
        ))}
      </ul>
    </div>
  );
}

const FIELDS: [string, string, string?][] = [
  ["full_name", "ชื่อ-นามสกุล *"],
  ["phone", "เบอร์โทร"],
  ["email", "อีเมล"],
  ["model", "รุ่นรถ"],
  ["plate", "ทะเบียน"],
  ["vin", "เลขตัวถัง"],
  ["registered_on", "วันจดทะเบียน", "date"],
  ["prb_end", "พ.ร.บ. หมด", "date"],
  ["tax_end", "ภาษีหมด", "date"],
  ["voluntary_end", "ประกันภาคสมัครใจหมด", "date"],
  ["insurer", "บริษัทประกัน"],
  ["note", "หมายเหตุ"],
];

const CAR_FIELDS = ["model", "plate", "vin", "registered_on", "prb_end", "tax_end", "voluntary_end"];

function PromoteCard({ lead, onDone }: { lead: Lead; onDone: (c?: { id: number; name: string; stage: Stage }) => void }) {
  const [f, setF] = useState<Record<string, string>>(lead.suggested || {});
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  // the group: from the sheet's column if it had one, else staff's pick, else a guess (has a car -> existing)
  const [picked, setPicked] = useState<Stage | null>((lead.suggested?.stage as Stage) || null);
  const set = (k: string, v: string) => setF((x) => ({ ...x, [k]: v }));
  const val = (k: string) => (f[k] || "").trim() || null;
  const hasCar = CAR_FIELDS.some((k) => val(k));
  const stage: Stage = picked || (hasCar ? "existing" : "new");

  async function promote() {
    setBusy(true);
    setErr("");
    const vehicle = {
      model: val("model"),
      plate: val("plate"),
      vin: val("vin"),
      registered_on: val("registered_on"),
    };
    const policies = (
      [
        ["prb", "prb_end"],
        ["tax", "tax_end"],
        ["voluntary", "voluntary_end"],
      ] as const
    )
      .filter(([, k]) => val(k))
      .map(([kind, k]) => ({ kind, end_date: val(k), insurer: kind === "voluntary" ? val("insurer") : null }));
    try {
      const r = await adminFetch<{ customer_id: number }>(`/leads_raw/${lead.id}/promote`, {
        method: "POST",
        body: JSON.stringify({
          full_name: val("full_name"),
          phone: val("phone"),
          email: val("email"),
          note: val("note"),
          stage,
          vehicle: Object.values(vehicle).some(Boolean) || policies.length ? vehicle : null,
          policies,
        }),
      });
      onDone({ id: r.customer_id, name: val("full_name") || "ลูกค้า", stage });
    } catch (e) {
      setErr(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="card space-y-3">
      <pre className="overflow-x-auto whitespace-pre-wrap rounded bg-slate-100 p-2 text-xs">
        #{lead.id} [{lead.source}] {JSON.stringify(lead.blob, null, 0)}
      </pre>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {FIELDS.map(([k, label, type]) => (
          <label key={k} className="text-xs text-slate-600">
            {label}
            <input className="input mt-0.5" type={type || "text"} value={f[k] || ""} onChange={(e) => set(k, e.target.value)} />
          </label>
        ))}
      </div>
      <p className="text-xs text-slate-500">ถ้าใส่วันจดทะเบียนแต่ไม่รู้วันหมด พ.ร.บ./ภาษี ระบบจะประมาณการให้และขอให้ลูกค้ายืนยัน</p>
      <fieldset className="space-y-1.5">
        <legend className="text-xs font-medium text-slate-600">
          กลุ่มลูกค้า {!picked && <span className="font-normal text-slate-500">(ระบบเลือกให้จากข้อมูล — กดเปลี่ยนได้)</span>}
        </legend>
        <StagePicker name={`stage-${lead.id}`} value={stage} onChange={setPicked} disabled={busy} />
        {stage !== "existing" && hasCar && (
          <p className="text-xs text-amber-700">แถวนี้มีข้อมูลรถ — ถ้าลูกค้ารับรถแล้ว ควรเลือก "ลูกค้าเก่า"</p>
        )}
      </fieldset>
      <div className="flex gap-2">
        <button className="btn-primary" disabled={busy || !val("full_name")} onClick={promote}>
          ยืนยันเป็น{STAGE_OF[stage].label}
        </button>
        <button
          className="btn-ghost"
          disabled={busy}
          onClick={() => adminFetch(`/leads_raw/${lead.id}/discard`, { method: "POST" }).then(() => onDone())}
        >
          ทิ้งแถวนี้
        </button>
      </div>
      {err && <p className="text-sm text-red-700">{err}</p>}
    </li>
  );
}

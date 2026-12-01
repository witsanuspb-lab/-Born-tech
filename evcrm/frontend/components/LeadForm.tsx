"use client";

import { useEffect, useState } from "react";
import { publicFetch } from "@/lib/api";

export default function LeadForm({ models }: { models: string[] }) {
  const [f, setF] = useState({
    kind: "test_drive",
    full_name: "",
    phone: "",
    email: "",
    model: "",
    preferred_date: "",
    message: "",
    website: "",
  });
  const [contact, setContact] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [state, setState] = useState<"" | "sending" | "done">("");
  const [err, setErr] = useState("");
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setF((x) => ({ ...x, [k]: e.target.value }));

  useEffect(() => {
    const m = new URLSearchParams(location.search).get("model");
    if (m) setF((x) => ({ ...x, model: m }));
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setState("sending");
    setErr("");
    try {
      await publicFetch("/public/leads", {
        method: "POST",
        body: JSON.stringify({
          ...f,
          email: f.email || null,
          model: f.model || null,
          preferred_date: f.preferred_date || null,
          message: f.message || null,
          consent_contact: contact,
          consent_marketing: marketing,
        }),
      });
      setState("done");
    } catch (e) {
      setErr(String((e as Error).message));
      setState("");
    }
  }

  if (state === "done")
    return (
      <div className="mt-6 rounded-2xl bg-brand-light p-6">
        <p className="text-lg font-bold">ได้รับข้อมูลแล้ว ขอบคุณค่ะ</p>
        <p className="mt-1 text-slate-700">พนักงานจะโทรกลับที่ {f.phone} เพื่อยืนยันเวลาภายในวันทำการ</p>
      </div>
    );

  const today = new Date().toISOString().slice(0, 10);
  return (
    <form onSubmit={submit} className="mt-6 grid gap-4 sm:grid-cols-2">
      <fieldset className="flex gap-2 sm:col-span-2">
        {[
          ["test_drive", "จองทดลองขับ"],
          ["enquiry", "สอบถามราคา / ไฟแนนซ์"],
        ].map(([v, label]) => (
          <label key={v} className={`btn cursor-pointer border ${f.kind === v ? "border-brand bg-brand-light" : "border-slate-300"}`}>
            <input type="radio" name="kind" value={v} checked={f.kind === v} onChange={set("kind")} className="sr-only" />
            {label}
          </label>
        ))}
      </fieldset>
      <label className="text-sm font-medium">
        ชื่อ-นามสกุล
        <input className="input mt-1" required autoComplete="name" value={f.full_name} onChange={set("full_name")} />
      </label>
      <label className="text-sm font-medium">
        เบอร์โทร
        <input className="input mt-1" required type="tel" inputMode="tel" autoComplete="tel" placeholder="08x-xxx-xxxx" value={f.phone} onChange={set("phone")} />
      </label>
      <label className="text-sm font-medium">
        รุ่นที่สนใจ
        <select className="input mt-1" value={f.model} onChange={set("model")}>
          <option value="">ยังไม่แน่ใจ</option>
          {models.map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
      </label>
      <label className="text-sm font-medium">
        วันที่สะดวก
        <input className="input mt-1" type="date" min={today} value={f.preferred_date} onChange={set("preferred_date")} />
      </label>
      <label className="text-sm font-medium sm:col-span-2">
        อีเมล (ถ้ามี)
        <input className="input mt-1" type="email" autoComplete="email" value={f.email} onChange={set("email")} />
      </label>
      <label className="text-sm font-medium sm:col-span-2">
        ข้อความเพิ่มเติม
        <textarea className="input mt-1 h-24" value={f.message} onChange={set("message")} />
      </label>
      {/* honeypot: hidden from people, filled by bots */}
      <input type="text" name="website" tabIndex={-1} autoComplete="off" className="hidden" value={f.website} onChange={set("website")} aria-hidden />
      <div className="space-y-2 text-sm sm:col-span-2">
        <label className="flex gap-2">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={contact} onChange={(e) => setContact(e.target.checked)} required />
          <span>ยินยอมให้ร้านใช้ชื่อและเบอร์โทรนี้ เพื่อติดต่อกลับเรื่องที่สอบถาม</span>
        </label>
        <label className="flex gap-2">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={marketing} onChange={(e) => setMarketing(e.target.checked)} />
          <span>ยินยอมรับข่าวสาร โปรโมชัน และข้อเสนอประกันภัย (ไม่บังคับ)</span>
        </label>
      </div>
      <div className="sm:col-span-2">
        <button className="btn-primary w-full py-3 text-base sm:w-auto sm:px-8" disabled={state === "sending"}>
          {state === "sending" ? "กำลังส่ง…" : "ส่งข้อมูล"}
        </button>
        {err && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{err}</p>}
      </div>
    </form>
  );
}

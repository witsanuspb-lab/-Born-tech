"use client";

import { useEffect, useId, useState } from "react";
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
  const id = useId();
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
      <div role="status" className="py-6">
        <p className="eyebrow text-success">ส่งข้อมูลแล้ว</p>
        <p className="mt-3 font-display text-h3 font-normal">ขอบคุณค่ะ คุณ{f.full_name}</p>
        <p className="mt-3 text-muted">พนักงานจะโทรกลับที่ {f.phone} เพื่อยืนยันเวลาภายในวันทำการ</p>
      </div>
    );

  const today = new Date().toISOString().slice(0, 10);
  const field = (name: string) => `${id}-${name}`;
  return (
    <form onSubmit={submit} className="grid gap-6 sm:grid-cols-2" noValidate={false}>
      <fieldset className="sm:col-span-2">
        <legend className="field-label">ต้องการ</legend>
        <div className="mt-3 flex flex-wrap gap-2">
          {[
            ["test_drive", "ทดลองขับ"],
            ["enquiry", "สอบถามราคา / ไฟแนนซ์"],
          ].map(([v, label]) => (
            <label
              key={v}
              className={`inline-flex h-11 cursor-pointer items-center rounded-full border px-5 text-small transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent has-[:focus-visible]:ring-offset-2 ${
                f.kind === v ? "border-ink bg-ink text-white" : "border-line-strong text-ink hover:border-ink"
              }`}
            >
              <input type="radio" name="kind" value={v} checked={f.kind === v} onChange={set("kind")} className="sr-only" />
              {label}
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        <label htmlFor={field("name")} className="field-label">ชื่อ-นามสกุล</label>
        <input id={field("name")} className="field" required autoComplete="name" value={f.full_name} onChange={set("full_name")} />
      </div>
      <div>
        <label htmlFor={field("phone")} className="field-label">เบอร์โทรศัพท์</label>
        <input id={field("phone")} className="field" required type="tel" inputMode="tel" autoComplete="tel" placeholder="08x-xxx-xxxx" value={f.phone} onChange={set("phone")} />
      </div>
      <div>
        <label htmlFor={field("model")} className="field-label">รุ่นที่สนใจ</label>
        <select id={field("model")} className="field" value={f.model} onChange={set("model")}>
          <option value="">ยังไม่แน่ใจ</option>
          {models.map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor={field("date")} className="field-label">วันที่สะดวก</label>
        <input id={field("date")} className="field" type="date" min={today} value={f.preferred_date} onChange={set("preferred_date")} />
      </div>
      <div className="sm:col-span-2">
        <label htmlFor={field("email")} className="field-label">
          อีเมล <span className="font-normal text-muted">(ไม่บังคับ)</span>
        </label>
        <input id={field("email")} className="field" type="email" autoComplete="email" value={f.email} onChange={set("email")} />
      </div>
      <div className="sm:col-span-2">
        <label htmlFor={field("msg")} className="field-label">
          ข้อความเพิ่มเติม <span className="font-normal text-muted">(ไม่บังคับ)</span>
        </label>
        <textarea id={field("msg")} className="field" value={f.message} onChange={set("message")} />
      </div>

      {/* honeypot: hidden from people, filled by bots */}
      <input type="text" name="website" tabIndex={-1} autoComplete="off" className="hidden" value={f.website} onChange={set("website")} aria-hidden />

      <div className="space-y-3 border-t border-line pt-6 text-small sm:col-span-2">
        <label className="flex gap-3">
          <input type="checkbox" className="check" checked={contact} onChange={(e) => setContact(e.target.checked)} required />
          <span>ยินยอมให้ร้านใช้ชื่อและเบอร์โทรนี้ เพื่อติดต่อกลับเรื่องที่สอบถาม</span>
        </label>
        <label className="flex gap-3">
          <input type="checkbox" className="check" checked={marketing} onChange={(e) => setMarketing(e.target.checked)} />
          <span className="text-muted">ยินยอมรับข่าวสาร โปรโมชัน และข้อเสนอประกันภัย (ไม่บังคับ)</span>
        </label>
      </div>

      <div className="sm:col-span-2">
        <button className="cta-primary w-full sm:w-auto" disabled={state === "sending"}>
          {state === "sending" ? "กำลังส่ง…" : "ส่งข้อมูล"}
        </button>
        {err && (
          <p role="alert" className="mt-4 text-small text-error">
            {err}
          </p>
        )}
      </div>
    </form>
  );
}

"use client";

import { useEffect, useState } from "react";
import { publicFetch } from "@/lib/api";

type Config = {
  liff_id: string;
  text_version: string;
  consent_service: string;
  consent_marketing: string;
  shop_name: string;
};

type Step = "loading" | "phone" | "otp" | "done" | "error";

export default function LiffRegister() {
  const [cfg, setCfg] = useState<Config | null>(null);
  const [idToken, setIdToken] = useState("");
  const [step, setStep] = useState<Step>("loading");
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [sentVia, setSentVia] = useState("");
  const [service, setService] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [result, setResult] = useState<{ customer_name: string; vehicles: string[] } | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const c = await publicFetch<Config>("/liff/config");
        setCfg(c);
        const devToken = new URLSearchParams(location.search).get("dev_token");
        if (!c.liff_id && devToken) {
          // local development without LINE: ?dev_token=dev:Uxxxx
          setIdToken(devToken);
          setStep("phone");
          return;
        }
        const liff = (await import("@line/liff")).default;
        await liff.init({ liffId: c.liff_id });
        if (!liff.isLoggedIn()) {
          liff.login({ redirectUri: location.href });
          return;
        }
        const tok = liff.getIDToken();
        if (!tok) throw new Error("ไม่ได้รับสิทธิ์ openid กรุณาตรวจการตั้งค่า LIFF scope");
        setIdToken(tok);
        setStep("phone");
      } catch (e) {
        setErr(String((e as Error).message || e));
        setStep("error");
      }
    })();
  }, []);

  async function act(fn: () => Promise<void>) {
    setBusy(true);
    setErr("");
    try {
      await fn();
    } catch (e) {
      setErr(String((e as Error).message || e));
    } finally {
      setBusy(false);
    }
  }

  const requestOtp = () =>
    act(async () => {
      const r = await publicFetch<{ sent_via: string; phone_masked: string }>("/liff/otp", {
        method: "POST",
        body: JSON.stringify({ id_token: idToken, phone }),
      });
      setSentVia(
        r.sent_via === "sms"
          ? `ส่งรหัสทาง SMS ไปที่ ${r.phone_masked} แล้ว`
          : r.sent_via === "email"
            ? "ส่งรหัสไปที่อีเมลที่ให้ไว้ตอนซื้อรถแล้ว"
            : "ขอรหัส 6 หลักจากพนักงานที่หน้าร้านได้เลยค่ะ",
      );
      setStep("otp");
    });

  const submit = () =>
    act(async () => {
      const r = await publicFetch<{ customer_name: string; vehicles: string[] }>("/liff/register", {
        method: "POST",
        body: JSON.stringify({
          id_token: idToken,
          phone,
          otp,
          consent_service: service,
          consent_marketing: marketing,
          text_version: cfg?.text_version,
        }),
      });
      setResult(r);
      setStep("done");
    });

  return (
    <main className="mx-auto min-h-screen max-w-md bg-white px-5 py-6">
      <p className="text-sm font-medium text-brand">{cfg?.shop_name}</p>
      <h1 className="mt-1 text-2xl font-bold">ลงทะเบียนรับประกันแบตเตอรี่ 8 ปี</h1>
      <p className="mt-2 text-sm text-slate-600">
        ยืนยันเบอร์โทรที่ใช้ซื้อรถ เพื่อผูกสิทธิ์รับประกัน และรับแจ้งเตือน พ.ร.บ. / ภาษี / ประกัน ก่อนครบกำหนดทาง LINE
      </p>

      {step === "loading" && <p className="mt-8 text-slate-500">กำลังเปิด…</p>}

      {step === "phone" && (
        <form
          className="mt-6 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            requestOtp();
          }}
        >
          <label className="block text-sm font-medium">
            เบอร์โทรศัพท์
            <input
              className="input mt-1 text-lg"
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              placeholder="08x-xxx-xxxx"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
          </label>
          <button className="btn-primary w-full py-3 text-base" disabled={busy}>
            ขอรหัสยืนยัน
          </button>
        </form>
      )}

      {step === "otp" && cfg && (
        <form
          className="mt-6 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          <p className="rounded-lg bg-brand-light p-3 text-sm">{sentVia}</p>
          <label className="block text-sm font-medium">
            รหัส 6 หลัก
            <input
              className="input mt-1 text-center text-2xl tracking-[0.5em]"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
              required
            />
          </label>

          <fieldset className="space-y-3 rounded-lg border border-slate-200 p-3">
            <legend className="px-1 text-sm font-medium">ความยินยอม (PDPA)</legend>
            <label className="flex gap-3 text-sm">
              <input type="checkbox" className="mt-1 h-5 w-5 shrink-0" checked={service} onChange={(e) => setService(e.target.checked)} />
              <span>
                <b>1. เพื่อการบริการหลังการขาย</b>
                <br />
                {cfg.consent_service}
              </span>
            </label>
            <label className="flex gap-3 text-sm">
              <input type="checkbox" className="mt-1 h-5 w-5 shrink-0" checked={marketing} onChange={(e) => setMarketing(e.target.checked)} />
              <span>
                <b>2. เพื่อการติดต่อทางการตลาด</b> (ไม่บังคับ)
                <br />
                {cfg.consent_marketing}
              </span>
            </label>
            <p className="text-xs text-slate-400">ฉบับข้อความ {cfg.text_version} · ถอนความยินยอมได้ทุกเมื่อโดยแจ้งในแชท</p>
          </fieldset>

          <button className="btn-primary w-full py-3 text-base" disabled={busy || otp.length !== 6}>
            ยืนยันการลงทะเบียน
          </button>
          <button type="button" className="w-full text-sm text-slate-500 underline" onClick={() => setStep("phone")}>
            เปลี่ยนเบอร์ / ขอรหัสใหม่
          </button>
        </form>
      )}

      {step === "done" && result && (
        <div className="mt-6 space-y-3 rounded-xl bg-brand-light p-4">
          <p className="text-lg font-bold">ลงทะเบียนเรียบร้อย</p>
          <p>คุณ{result.customer_name}</p>
          {result.vehicles.length > 0 && <p className="text-sm">รถ: {result.vehicles.join(", ")}</p>}
          <p className="text-sm text-slate-700">เราจะแจ้งเตือนทาง LINE ก่อนวันครบกำหนดค่ะ ปิดหน้านี้ได้เลย</p>
        </div>
      )}

      {err && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{err}</p>}
    </main>
  );
}

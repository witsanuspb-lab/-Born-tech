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
    <div className="page min-h-screen">
      <header className="bg-ink px-5 pb-10 pt-8 text-on-dark">
        <div className="mx-auto max-w-md">
          <p className="font-display text-small tracking-wide text-on-dark-muted">{cfg?.shop_name}</p>
          <h1 className="mt-4 font-display text-[30px] font-light leading-tight">ลงทะเบียนรับประกัน แบตเตอรี่&nbsp;8&nbsp;ปี</h1>
          <p className="mt-3 text-small text-on-dark-muted">
            ยืนยันเบอร์โทรที่ใช้ซื้อรถ เพื่อผูกสิทธิ์รับประกัน และรับแจ้งเตือน พ.ร.บ. ภาษี และประกัน ก่อนครบกำหนดทาง&nbsp;LINE
          </p>
          <ol className="mt-6 flex gap-2" aria-label="ขั้นตอน">
            {["เบอร์โทร", "ยืนยันรหัส", "เสร็จ"].map((label, i) => {
              const at = step === "phone" ? 0 : step === "otp" ? 1 : step === "done" ? 2 : -1;
              return (
                <li key={label} className="flex-1" aria-current={i === at ? "step" : undefined}>
                  <div className={`h-0.5 ${i <= at ? "bg-accent-on-dark" : "bg-white/15"}`} />
                  <span className={`mt-2 block text-[13px] ${i <= at ? "text-on-dark" : "text-on-dark-muted"}`}>{label}</span>
                </li>
              );
            })}
          </ol>
        </div>
      </header>

      <main className="mx-auto max-w-md px-5 py-8">
        {step === "loading" && <p className="text-muted">กำลังเปิด…</p>}

        {step === "phone" && (
          <form
            className="space-y-6"
            onSubmit={(e) => {
              e.preventDefault();
              requestOtp();
            }}
          >
            <div>
              <label htmlFor="phone" className="field-label">เบอร์โทรศัพท์ที่ใช้ซื้อรถ</label>
              <input
                id="phone"
                className="field text-lead"
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                placeholder="08x-xxx-xxxx"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
              />
            </div>
            <button className="cta-primary w-full" disabled={busy}>
              ขอรหัสยืนยัน
            </button>
          </form>
        )}

        {step === "otp" && cfg && (
          <form
            className="space-y-6"
            onSubmit={(e) => {
              e.preventDefault();
              submit();
            }}
          >
            <p role="status" className="rounded-sm border border-accent/30 bg-accent-soft p-4 text-small">{sentVia}</p>
            <div>
              <label htmlFor="otp" className="field-label">รหัส 6 หลัก</label>
              <input
                id="otp"
                className="field text-center font-display text-[28px] tracking-[0.5em]"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                required
              />
            </div>

            <fieldset className="space-y-4 border-t border-line pt-6">
              <legend className="field-label">ความยินยอม (PDPA)</legend>
              <label className="flex gap-3 text-small">
                <input type="checkbox" className="check" checked={service} onChange={(e) => setService(e.target.checked)} />
                <span>
                  <b className="font-medium">1. เพื่อการบริการหลังการขาย</b>
                  <span className="mt-1 block text-muted">{cfg.consent_service}</span>
                </span>
              </label>
              <label className="flex gap-3 text-small">
                <input type="checkbox" className="check" checked={marketing} onChange={(e) => setMarketing(e.target.checked)} />
                <span>
                  <b className="font-medium">2. เพื่อการติดต่อทางการตลาด</b> <span className="text-muted">(ไม่บังคับ)</span>
                  <span className="mt-1 block text-muted">{cfg.consent_marketing}</span>
                </span>
              </label>
              <p className="text-[13px] text-muted">ฉบับข้อความ {cfg.text_version} · ถอนความยินยอมได้ทุกเมื่อโดยแจ้งในแชท</p>
            </fieldset>

            <button className="cta-primary w-full" disabled={busy || otp.length !== 6}>
              ยืนยันการลงทะเบียน
            </button>
            <button type="button" className="link mx-auto block text-small" onClick={() => setStep("phone")}>
              เปลี่ยนเบอร์ / ขอรหัสใหม่
            </button>
          </form>
        )}

        {step === "done" && result && (
          <div role="status">
            <p className="eyebrow text-success">ลงทะเบียนเรียบร้อย</p>
            <p className="mt-3 font-display text-h3 font-normal">คุณ{result.customer_name}</p>
            {result.vehicles.length > 0 && (
              <dl className="mt-6 border-t border-line">
                {result.vehicles.map((v) => (
                  <div key={v} className="flex justify-between border-b border-line py-3 text-small">
                    <dt className="text-muted">รถ</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
            )}
            <p className="mt-6 text-muted">เราจะแจ้งเตือนทาง LINE ก่อนวันครบกำหนด ปิดหน้านี้ได้เลย</p>
          </div>
        )}

        {err && (
          <p role="alert" className="mt-6 rounded-sm border border-error/30 bg-error/5 p-4 text-small text-error">
            {err}
          </p>
        )}
      </main>
    </div>
  );
}

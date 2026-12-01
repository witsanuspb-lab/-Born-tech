/** Admin API lives behind /admin/api (Caddy basic-auth); public API behind /api. */
export async function adminFetch<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/admin/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    credentials: "same-origin",
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {}
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export async function publicFetch<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "เกิดข้อผิดพลาด กรุณาลองใหม่");
  return body as T;
}

export const KIND_LABEL: Record<string, string> = {
  prb: "พ.ร.บ.",
  tax: "ภาษีรถยนต์",
  voluntary: "ประกันภาคสมัครใจ",
  battery: "ประกันแบตเตอรี่",
  charger: "ประกันเครื่องชาร์จ",
};

export const TIER_LABEL: Record<string, string> = { t1: "ชั้น 1", t2plus: "ชั้น 2+", t3: "ชั้น 3" };

/** What staff see for each interaction type (customer history, latest activity). */
export const ACTIVITY_LABEL: Record<string, string> = {
  test_drive: "ขอทดลองขับ",
  enquiry: "สอบถามราคา / ไฟแนนซ์",
  import: "นำเข้าข้อมูล",
  note: "บันทึก",
  call: "โทรคุย",
  quote_request: "ขอใบเสนอราคา",
  confirm_date_request: "ขอแจ้งวันครบกำหนด",
  date_reply: "ลูกค้าแจ้งวันที่",
  service_request: "นัดเข้าศูนย์",
  staff_request: "ขอคุยกับพนักงาน",
  line_in: "ข้อความ LINE",
  line_linked: "ผูก LINE แล้ว",
  line_follow: "เพิ่มเพื่อน LINE",
  line_unfollow: "บล็อก LINE",
  handover_code: "ออกรหัสลงทะเบียน",
  renewed: "ต่ออายุแล้ว",
  lost: "ไม่ต่อ",
  pdpa_erased: "ลบข้อมูลตาม PDPA",
};

export const fmtDateTime = (iso: string | null | undefined, be: boolean) => {
  if (!iso) return "-";
  const d = new Date(iso);
  const date = d.toLocaleDateString("th-TH-u-ca-" + (be ? "buddhist" : "gregory"), { day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Bangkok" });
  const time = d.toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Bangkok" });
  return `${date} ${time} น.`;
};

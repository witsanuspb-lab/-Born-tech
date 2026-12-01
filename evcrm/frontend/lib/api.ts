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

"use client";

import { STAGES, STAGE_OF, type Stage } from "@/lib/api";

export function StageBadge({ stage }: { stage: Stage }) {
  const s = STAGE_OF[stage];
  if (!s) return null;
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${s.badge}`}>{s.label}</span>;
}

/** Three-way pill choice: ลูกค้าใหม่ / ลูกค้าจอง / ลูกค้าเก่า. */
export function StagePicker({
  value,
  onChange,
  disabled,
  name = "stage",
}: {
  value: Stage;
  onChange: (s: Stage) => void;
  disabled?: boolean;
  name?: string;
}) {
  return (
    <div role="radiogroup" aria-label="กลุ่มลูกค้า" className="grid gap-2 sm:grid-cols-3">
      {STAGES.map((s, i) => {
        const on = s.value === value;
        return (
          <label
            key={s.value}
            className={`flex cursor-pointer items-start gap-2 rounded-lg border p-3 text-sm transition ${
              on ? "border-brand bg-brand-light ring-1 ring-brand" : "border-slate-200 bg-white hover:border-slate-400"
            } ${disabled ? "pointer-events-none opacity-60" : ""}`}
          >
            <input
              type="radio"
              className="mt-1 accent-[#0F766E]"
              name={name}
              value={s.value}
              checked={on}
              disabled={disabled}
              onChange={() => onChange(s.value)}
            />
            <span>
              <span className="block font-semibold">
                {i + 1}. {s.label}
              </span>
              <span className="block text-xs text-slate-600">{s.hint}</span>
            </span>
          </label>
        );
      })}
    </div>
  );
}

import { baht, headline, type Model, type Trim } from "./catalog";

const ROWS: { label: string; value: (t: Trim) => string | null }[] = [
  { label: "ระยะทางวิ่งสูงสุด", value: (t) => (t.range_km ? `${t.range_km} กม.${t.range_standard ? ` (${t.range_standard})` : ""}` : null) },
  { label: "อัตราเร่ง 0–100 กม./ชม.", value: (t) => (t.accel_s ? `${Number(t.accel_s)} วินาที` : null) },
  { label: "กำลังสูงสุด", value: (t) => (t.power_hp ? `${t.power_hp} แรงม้า` : null) },
  { label: "ระบบขับเคลื่อน", value: (t) => t.drivetrain },
  { label: "แบตเตอรี่", value: (t) => (t.battery_kwh ? `${Number(t.battery_kwh)} kWh` : null) },
  { label: "จำนวนที่นั่ง", value: (t) => (t.seats ? `${t.seats} ที่นั่ง` : null) },
  { label: "ล้ออัลลอย", value: (t) => (t.wheel_in ? `${t.wheel_in} นิ้ว` : null) },
  { label: "ราคา", value: (t) => (t.price ? baht(Number(t.price)) : "สอบถามราคา") },
];

function Stat({ value, unit, label }: { value: string; unit?: string; label: string }) {
  return (
    <div className="border-t border-line py-5 sm:border-l sm:border-t-0 sm:px-6 sm:py-0 sm:first:border-l-0 sm:first:pl-0">
      <div className="font-display text-stat font-light sm:text-[40px]">
        {value}
        {unit && <span className="ml-1 text-small font-normal text-muted">{unit}</span>}
      </div>
      <div className="mt-1 text-small text-muted">{label}</div>
    </div>
  );
}

/** heroPhoto: a photo already used in the page hero, so it isn't shown twice. */
export default function ModelSection({ model, index, heroPhoto }: { model: Model; index: number; heroPhoto?: string }) {
  const h = headline(model);
  const gallery = model.photos.filter((p) => p.src !== heroPhoto).slice(0, 2);
  const rows = ROWS.filter((r) => model.trims.some((t) => r.value(t)));
  const slug = model.name.toLowerCase().replace(/\s+/g, "-");

  return (
    <article id={slug} aria-labelledby={`${slug}-name`} className={index > 0 ? "mt-24 sm:mt-32" : ""}>
      {/* showroom frame: cut-out car on a dark studio floor */}
      <div className="relative aspect-[16/10] overflow-hidden rounded-sm bg-ink sm:aspect-[21/9]">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_70%_60%_at_50%_75%,#2A2E31_0%,#0E1113_70%)]">
          <div className="absolute inset-x-0 bottom-[22%] h-px bg-white/10" />
        </div>
        {model.image ? (
          <>
            {/* floor shadow under the car */}
            <div className="absolute bottom-[17%] left-1/2 h-[7%] w-[62%] -translate-x-1/2 rounded-[50%] bg-black/70 blur-xl" />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={model.image}
              alt={`${model.name} ภาพด้านข้าง`}
              loading={index === 0 ? "eager" : "lazy"}
              decoding="async"
              className="absolute inset-x-[10%] bottom-[15%] h-[68%] w-[80%] object-contain object-bottom"
            />
          </>
        ) : (
          <span className="absolute bottom-[24%] left-1/2 -translate-x-1/2 whitespace-nowrap font-display text-[13vw] font-light leading-none text-white/[0.06] sm:text-[9vw]">
            {model.name}
          </span>
        )}
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          {model.brand && <p className="eyebrow">{model.brand}</p>}
          <h3 id={`${slug}-name`} className="mt-2 font-display text-h2-sm font-light sm:text-h2">
            {model.name}
          </h3>
          {model.tagline && <p className="mt-2 text-lead text-muted">{model.tagline}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <p className="mr-2 text-small text-muted">
            {h.fromPrice ? <>เริ่มต้น <span className="font-display text-h3 text-ink">{baht(h.fromPrice)}</span></> : "สอบถามราคาได้ที่โชว์รูม"}
          </p>
          <a href={`?model=${encodeURIComponent(model.name)}#test-drive`} className="cta-primary">
            ทดลองขับ {model.name}
          </a>
          {model.brochure && (
            <a href={model.brochure} className="cta-secondary" target="_blank" rel="noopener">
              ดาวน์โหลดโบรชัวร์
            </a>
          )}
        </div>
      </div>

      <div className="mt-10 grid sm:grid-cols-4 sm:border-y sm:border-line sm:py-6">
        {h.range && <Stat value={String(h.range)} unit="กม." label={`วิ่งได้สูงสุด${h.rangeStd ? ` (${h.rangeStd})` : ""}`} />}
        {h.accel && <Stat value={String(h.accel)} unit="วินาที" label="0–100 กม./ชม." />}
        {h.power && <Stat value={String(h.power)} unit="แรงม้า" label="กำลังสูงสุด" />}
        {h.seats && <Stat value={h.seats} unit="ที่นั่ง" label="ห้องโดยสาร" />}
      </div>

      {gallery.length > 0 && (
        <div className={`mt-12 grid gap-4 ${gallery.length > 1 ? "sm:grid-cols-2" : ""}`}>
          {gallery.map((p) => (
            <figure key={p.src} className="overflow-hidden rounded-sm bg-ink">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={p.src}
                alt={p.alt}
                loading="lazy"
                decoding="async"
                className={`w-full object-cover ${gallery.length > 1 ? "aspect-[4/3]" : "aspect-[21/9]"}`}
              />
            </figure>
          ))}
        </div>
      )}

      {model.trims.length > 0 && (
        <div className="mt-12">
          <h4 className="font-display text-h3 font-normal">เลือกรุ่นย่อย</h4>

          {/* desktop: comparison table */}
          <table className="mt-6 hidden w-full border-collapse text-left md:table">
            <caption className="sr-only">เปรียบเทียบรุ่นย่อย {model.name}</caption>
            <thead>
              <tr className="border-b border-ink">
                <th scope="col" className="w-1/4 py-4 pr-4 text-small font-normal text-muted">รุ่นย่อย</th>
                {model.trims.map((t) => (
                  <th key={t.id} scope="col" className="py-4 pr-4 font-display text-[19px] font-medium">
                    {t.variant}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.label} className="border-b border-line">
                  <th scope="row" className="py-4 pr-4 text-small font-normal text-muted">{r.label}</th>
                  {model.trims.map((t) => (
                    <td key={t.id} className="py-4 pr-4">{r.value(t) ?? "–"}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>

          {/* mobile: one block per trim */}
          <div className="mt-6 space-y-4 md:hidden">
            {model.trims.map((t) => (
              <section key={t.id} className="rounded-sm border border-line bg-surface p-5" aria-label={t.variant ?? model.name}>
                <h5 className="font-display text-[19px] font-medium">{t.variant}</h5>
                <dl className="mt-3 divide-y divide-line">
                  {rows.map((r) => (
                    <div key={r.label} className="flex justify-between gap-4 py-2.5 text-small">
                      <dt className="text-muted">{r.label}</dt>
                      <dd className="text-right">{r.value(t) ?? "–"}</dd>
                    </div>
                  ))}
                </dl>
              </section>
            ))}
          </div>

          <p className="mt-4 text-[13px] leading-relaxed text-muted">
            ข้อมูลจำเพาะจากเว็บไซต์ผู้ผลิต
            {h.rangeStd ? ` · ระยะทางวิ่งอ้างอิงผลทดสอบในห้องปฏิบัติการตามมาตรฐาน ${h.rangeStd} ระยะทางจริงขึ้นอยู่กับสภาพการขับขี่` : ""}
            {model.source && (
              <>
                {" · "}
                <a href={model.source} className="link" target="_blank" rel="noopener">ดูรายละเอียดที่ผู้ผลิต</a>
              </>
            )}
          </p>
        </div>
      )}
    </article>
  );
}

import LeadForm from "@/components/LeadForm";
import ModelSection from "@/components/site/ModelSection";
import SiteHeader from "@/components/site/SiteHeader";
import { groupModels, headline, type Trim } from "@/components/site/catalog";
import type { Metadata } from "next";
import { dealerJsonLd, seoDescription, seoTitle } from "@/lib/seo";
import { SHOP as SHOP_INFO } from "@/lib/shop";

// Rendered per request (catalog data itself is cached 5 min in getCatalog), so a fresh
// deploy never serves a page that was pre-built while the API was not up yet.
export const dynamic = "force-dynamic";

// Shop facts: lib/shop.ts (defaults for this shop, overridable from .env)
const { name: SHOP, phone: PHONE, lineUrl: LINE_URL, facebookUrl: FB_URL, address: ADDRESS, hours: HOURS, mapUrl: MAP_URL, area: PROVINCE } = SHOP_INFO;
const DEV = process.env.NODE_ENV !== "production";

async function getCatalog(): Promise<Trim[]> {
  try {
    const res = await fetch(`${process.env.API_INTERNAL_URL || "http://localhost:8000"}/public/vehicles`, {
      next: { revalidate: 300 },
    });
    return res.ok ? res.json() : [];
  } catch {
    return []; // API down at build time: page still renders, catalog fills in on revalidate
  }
}

/** Marks a fact the shop still has to provide. Visible in development only. */
function Todo({ children }: { children: React.ReactNode }) {
  return DEV ? <span className="rounded-sm bg-warning/15 px-1.5 text-warning">[{children}]</span> : null;
}

const OWNERSHIP = [
  ["รับประกันแบตเตอรี่ 8 ปี", "ลงทะเบียนผ่าน LINE ตอนรับรถ สิทธิ์ผูกกับเบอร์โทรของคุณ ไม่ต้องเก็บเอกสารเอง"],
  ["เตือนก่อนครบกำหนดทุกปี", "พ.ร.บ. ภาษี และประกันภัย แจ้งทาง LINE ล่วงหน้า 60 วัน พร้อมใบเสนอราคาต่ออายุ ตอบกลับในแชทได้ทันที"],
  ["นัดเข้าศูนย์บริการผ่าน LINE", "แจ้งวันและช่วงเวลาที่สะดวกในแชท พนักงานยืนยันนัดให้ ไม่ต้องโทรรอสาย"],
];

export async function generateMetadata(): Promise<Metadata> {
  const models = groupModels(await getCatalog());
  const title = seoTitle(models);
  const description = seoDescription(models);
  const photo = models[0]?.photos[0];
  return {
    metadataBase: new URL(SHOP_INFO.url),
    title: { absolute: title },
    description,
    alternates: { canonical: "/" },
    openGraph: {
      type: "website",
      locale: "th_TH",
      url: "/",
      siteName: SHOP,
      title,
      description,
      images: photo ? [{ url: photo.src, alt: photo.alt }] : undefined,
    },
    twitter: { card: "summary_large_image", title, description },
    robots: { index: true, follow: true },
  };
}

export default async function Home() {
  const models = groupModels(await getCatalog());
  const featured = models[0];
  const fh = featured ? headline(featured) : null;
  const heroPhoto = featured?.photos[0];
  const brands = [...new Set(models.map((m) => m.brand).filter(Boolean))].join(" · ");

  return (
    <div className="page" id="top">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: dealerJsonLd(models) }} />
      <SiteHeader shop={SHOP} phone={PHONE} />

      {/* ------------------------------------------------ hero */}
      <section className="relative overflow-hidden bg-ink text-on-dark sm:flex sm:min-h-[88vh] sm:flex-col sm:justify-end">
        {heroPhoto ? (
          // phone: the photo is its own block above the text; tablet/desktop: full-bleed behind it
          <div className="relative h-[56vh] min-h-[340px] sm:absolute sm:inset-0 sm:h-auto sm:min-h-0">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={heroPhoto.src}
              alt={heroPhoto.alt}
              {...{ fetchpriority: "high" }}
              className="absolute inset-0 h-full w-full object-cover object-[68%_center]"
            />
            {/* phone: darken the top for the header, fade the bottom into the text area */}
            <div className="absolute inset-0 bg-gradient-to-b from-ink/80 via-ink/10 to-ink sm:hidden" />
            {/* tablet/desktop: text column on the left stays dark whatever the photo is */}
            <div className="absolute inset-0 hidden bg-gradient-to-r from-ink from-15% via-ink/80 via-45% to-ink/0 sm:block" />
            <div className="absolute inset-0 hidden bg-gradient-to-t from-ink via-ink/20 to-ink/50 sm:block" />
          </div>
        ) : (
          <div aria-hidden className="absolute inset-0 bg-[radial-gradient(ellipse_80%_55%_at_60%_70%,#2A2E31_0%,#0E1113_65%)]" />
        )}

        <div className={`wrap relative pb-14 sm:pb-20 sm:pt-32 ${heroPhoto ? "-mt-10 pt-0" : "pt-32"}`}>
          <h1 className="eyebrow text-on-dark">
            {brands ? `ตัวแทนจำหน่าย ${brands}` : "ตัวแทนจำหน่ายรถยนต์ไฟฟ้า"}
            {PROVINCE ? ` · ${PROVINCE}` : ""}
          </h1>
          <p className="mt-5 max-w-[14em] font-display text-display-sm font-light sm:text-display">
            รถยนต์ไฟฟ้า พร้อมคนดูแลตลอดอายุการใช้งาน
          </p>
          <p className="mt-6 max-w-measure text-lead text-on-dark">
            ทดลองขับได้ทุกรุ่น พร้อมไฟแนนซ์และประกันภัย แจ้งเตือน พ.ร.บ. ภาษี และประกันให้ทุกปีทาง&nbsp;LINE
          </p>
          <div className="mt-10 flex flex-wrap gap-3">
            <a href="#test-drive" className="cta-light">จองทดลองขับ</a>
            <a href="#models" className="cta-secondary-dark">ดูรุ่นและสเปก</a>
          </div>

          {featured && fh && (
            <dl className="mt-16 grid grid-cols-3 border-t border-white/15 pt-6 sm:mt-24 sm:max-w-3xl">
              <div className="col-span-3 mb-4 sm:mb-6">
                <dt className="sr-only">รุ่นแนะนำ</dt>
                <dd className="text-small text-on-dark-muted">
                  <span className="font-display text-on-dark">{featured.name}</span>
                  {featured.tagline ? ` — ${featured.tagline}` : ""}
                </dd>
              </div>
              {[
                fh.range && [String(fh.range), "กม.", `วิ่งได้สูงสุด${fh.rangeStd ? ` (${fh.rangeStd})` : ""}`],
                fh.accel && [String(fh.accel), "วินาที", "0–100 กม./ชม. (รุ่นที่เร็วที่สุด)"],
                fh.power && [String(fh.power), "แรงม้า", "กำลังสูงสุด"],
              ]
                .filter((x): x is string[] => Boolean(x))
                .map(([v, u, l]) => (
                  <div key={l} className="flex flex-col-reverse justify-end pr-3">
                    <dt className="mt-1 text-[13px] leading-snug text-on-dark-muted sm:text-small">{l}</dt>
                    <dd className="font-display text-[28px] font-light leading-tight sm:text-[44px]">
                      {v}
                      <span className="ml-1 text-small font-normal text-on-dark-muted">{u}</span>
                    </dd>
                  </div>
                ))}
            </dl>
          )}
        </div>
      </section>

      <main id="main">
        {/* ------------------------------------------------ models */}
        <section id="models" className="scroll-mt-20 py-20 sm:py-32">
          <div className="wrap">
            <p className="eyebrow">รุ่นรถ</p>
            <h2 className="mt-3 max-w-[16em] font-display text-h2-sm font-light sm:text-h2">เลือกรุ่นที่ใช่ แล้วมาลองขับจริง</h2>
            {models.length === 0 ? (
              <p className="mt-6 text-muted">กำลังอัปเดตรายการรถ สอบถามได้ที่ฟอร์มด้านล่าง</p>
            ) : (
              <div className="mt-14">
                {models.map((m, i) => (
                  <ModelSection key={m.key} model={m} index={i} heroPhoto={heroPhoto?.src} />
                ))}
              </div>
            )}
          </div>
        </section>

        {/* ------------------------------------------------ ownership */}
        <section id="ownership" className="scroll-mt-20 bg-surface py-20 sm:py-32">
          <div className="wrap grid gap-12 lg:grid-cols-[5fr_7fr]">
            <div>
              <p className="eyebrow">หลังการขาย</p>
              <h2 className="mt-3 font-display text-h2-sm font-light sm:text-h2">ซื้อแล้ว เราดูแลต่อ</h2>
              <p className="mt-5 max-w-measure text-muted">
                ทุกอย่างหลังรับรถอยู่ใน LINE ของร้าน ตั้งแต่ลงทะเบียนรับประกัน ไปจนถึงเตือนต่อประกันปีถัดไป
              </p>
            </div>
            <ol className="border-t border-ink">
              {OWNERSHIP.map(([title, text], i) => (
                <li key={title} className="grid grid-cols-[3.5rem_1fr] gap-4 border-b border-line py-8 sm:grid-cols-[5rem_1fr]">
                  <span className="font-display text-h3 font-light text-muted" aria-hidden>
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <div>
                    <h3 className="font-display text-h3 font-normal">{title}</h3>
                    <p className="mt-2 max-w-measure text-muted">{text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ------------------------------------------------ showroom */}
        {(ADDRESS || HOURS || PHONE || DEV) && (
          <section id="showroom" className="py-20 sm:py-28">
            <div className="wrap grid gap-10 lg:grid-cols-[5fr_7fr]">
              <div>
                <p className="eyebrow">โชว์รูม</p>
                <h2 className="mt-3 font-display text-h2-sm font-light sm:text-h2">แวะมาดูรถตัวจริง</h2>
              </div>
              <dl className="grid gap-8 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)]">
                {(ADDRESS || DEV) && (
                  <div>
                    <dt className="text-small text-muted">ที่อยู่</dt>
                    <dd className="mt-2">
                      {ADDRESS ? (() => {
                        // "Zeekr House Srinakarin 47 แขวง..." -> place name on line 1, Thai address below
                        const m = ADDRESS.match(/^([^\u0E00-\u0E7F]+?)\s+([\u0E00-\u0E7F].*)$/);
                        return m ? (<><span className="block">{m[1]}</span><span className="block text-muted">{m[2]}</span></>) : ADDRESS;
                      })() : <Todo>SHOP_ADDRESS</Todo>}
                    </dd>
                    {MAP_URL && (
                      <dd className="mt-3">
                        <a className="link text-small" href={MAP_URL} target="_blank" rel="noopener">นำทางด้วย Google Maps</a>
                      </dd>
                    )}
                  </div>
                )}
                {(HOURS || DEV) && (
                  <div>
                    <dt className="text-small text-muted">เวลาเปิด</dt>
                    <dd className="mt-2 whitespace-pre-line">{HOURS || <Todo>SHOP_HOURS</Todo>}</dd>
                  </div>
                )}
                {(PHONE || LINE_URL || FB_URL || DEV) && (
                  <div>
                    <dt className="text-small text-muted">ติดต่อ</dt>
                    <dd className="mt-2">{PHONE ? <a className="link" href={`tel:${PHONE}`}>{PHONE}</a> : <Todo>SHOP_PHONE</Todo>}</dd>
                    {LINE_URL && (
                      <dd className="mt-2">
                        <a className="link" href={LINE_URL} target="_blank" rel="noopener">LINE Official Account</a>
                      </dd>
                    )}
                    {FB_URL && (
                      <dd className="mt-2">
                        <a className="link" href={FB_URL} target="_blank" rel="noopener me">Facebook ZEEKR Srinakarin by Pach</a>
                      </dd>
                    )}
                  </div>
                )}
              </dl>
            </div>
          </section>
        )}

        {/* ------------------------------------------------ test drive */}
        <section id="test-drive" className="scroll-mt-20 border-t border-line py-20 sm:py-32">
          <div className="wrap grid gap-12 lg:grid-cols-[5fr_7fr]">
            <div>
              <p className="eyebrow">ทดลองขับ</p>
              <h2 className="mt-3 font-display text-h2-sm font-light sm:text-h2">นัดวันลองขับ</h2>
              <p className="mt-5 max-w-measure text-muted">
                เลือกรุ่นและวันที่สะดวก พนักงานจะโทรยืนยันเวลาภายในวันทำการ
              </p>
              {PHONE && (
                <p className="mt-8 text-small text-muted">
                  หรือโทรหาเรา <a className="link" href={`tel:${PHONE}`}>{PHONE}</a>
                </p>
              )}
            </div>
            <div className="rounded-sm border border-line bg-surface p-6 sm:p-10">
              <LeadForm models={models.map((m) => m.name)} />
            </div>
          </div>
        </section>
      </main>

      {/* ------------------------------------------------ footer */}
      <footer className="bg-ink text-on-dark">
        <div className="wrap grid gap-10 py-14 sm:grid-cols-2">
          <div>
            <p className="font-display text-[19px] font-medium tracking-wide">{SHOP}</p>
            {ADDRESS && <p className="mt-3 max-w-sm text-small text-on-dark-muted">{ADDRESS}</p>}
          </div>
          <div className="flex flex-col gap-2 text-small sm:items-end">
            {PHONE && <a href={`tel:${PHONE}`} className="hover:text-white">โทร {PHONE}</a>}
            {LINE_URL && <a href={LINE_URL} className="hover:text-white" target="_blank" rel="noopener">LINE Official Account</a>}
            {FB_URL && <a href={FB_URL} className="hover:text-white" target="_blank" rel="noopener me">Facebook</a>}
          </div>
        </div>
        <div className="wrap border-t border-white/10 py-6 text-[13px] leading-relaxed text-on-dark-muted">
          © {new Date().getFullYear()} {SHOP} · ภาพและข้อมูลจำเพาะใช้เพื่อประกอบการนำเสนอ อาจแตกต่างจากรถที่จำหน่ายจริง
          {brands && ` · ภาพรถจาก ${brands} · ${brands} และชื่อรุ่นเป็นเครื่องหมายการค้าของเจ้าของสิทธิ์`}
        </div>
      </footer>
    </div>
  );
}

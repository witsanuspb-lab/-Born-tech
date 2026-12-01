import LeadForm from "@/components/LeadForm";

type Model = {
  id: number;
  model: string;
  variant: string | null;
  price: string | null;
  range_km: number | null;
  battery_kwh: string | null;
  seats: number | null;
  image_url: string | null;
  blurb: string | null;
};

export const revalidate = 300;

const SHOP = process.env.NEXT_PUBLIC_SHOP_NAME || "BORN TECH EV";
const PHONE = process.env.NEXT_PUBLIC_SHOP_PHONE || "";
const LINE_URL = process.env.NEXT_PUBLIC_LINE_ADD_URL || "";

async function getCatalog(): Promise<Model[]> {
  try {
    const res = await fetch(`${process.env.API_INTERNAL_URL || "http://localhost:8000"}/public/vehicles`, {
      next: { revalidate: 300 },
    });
    return res.ok ? res.json() : [];
  } catch {
    return []; // API down at build time: page still renders, catalog fills in on revalidate
  }
}

const baht = (v: string | null) =>
  v == null ? "สอบถามราคา" : `${new Intl.NumberFormat("th-TH").format(Number(v))} บาท`;

export default async function Home() {
  const models = await getCatalog();
  return (
    <div className="bg-white">
      <header className="border-b border-slate-200">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
          <span className="text-lg font-bold tracking-tight">{SHOP}</span>
          <nav className="flex items-center gap-3 text-sm">
            <a href="#models" className="hidden hover:text-brand sm:inline">รุ่นรถ</a>
            <a href="#after-sales" className="hidden hover:text-brand sm:inline">บริการหลังการขาย</a>
            {PHONE && (
              <a href={`tel:${PHONE}`} className="btn-ghost">
                โทร {PHONE}
              </a>
            )}
            <a href="#test-drive" className="btn-primary">จองทดลองขับ</a>
          </nav>
        </div>
      </header>

      <section className="bg-gradient-to-b from-brand-light/60 to-white">
        <div className="mx-auto max-w-6xl px-4 py-14 sm:py-20">
          <h1 className="max-w-2xl text-3xl font-bold leading-tight sm:text-5xl">
            รถยนต์ไฟฟ้า พร้อมคนดูแลตลอดอายุการใช้งาน
          </h1>
          <p className="mt-4 max-w-xl text-lg text-slate-600">
            ทดลองขับได้ทุกรุ่น ไฟแนนซ์ ประกันภัย ติดตั้งเครื่องชาร์จ และเตือนต่อ พ.ร.บ. / ภาษี / ประกันให้ทุกปีทาง LINE
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href="#test-drive" className="btn-primary px-5 py-3 text-base">จองทดลองขับ</a>
            <a href="#models" className="btn-ghost px-5 py-3 text-base">ดูรุ่นรถและราคา</a>
          </div>
        </div>
      </section>

      <section id="models" className="mx-auto max-w-6xl px-4 py-14">
        <h2 className="text-2xl font-bold">รุ่นรถและราคา</h2>
        {models.length === 0 ? (
          <p className="mt-4 text-slate-500">กำลังอัปเดตรายการรถ สอบถามราคาได้ที่ฟอร์มด้านล่าง</p>
        ) : (
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {models.map((m) => (
              <article key={m.id} className="flex flex-col overflow-hidden rounded-2xl border border-slate-200">
                {m.image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={m.image_url} alt={`${m.model} ${m.variant ?? ""}`} className="aspect-[16/10] w-full object-cover" />
                ) : (
                  <div className="flex aspect-[16/10] items-end bg-gradient-to-br from-slate-800 to-brand-dark p-5">
                    <span className="text-3xl font-bold text-white/90">{m.model}</span>
                  </div>
                )}
                <div className="flex flex-1 flex-col p-5">
                  <h3 className="text-lg font-bold">
                    {m.model} <span className="font-normal text-slate-500">{m.variant}</span>
                  </h3>
                  <p className="mt-1 text-xl font-bold text-brand">{baht(m.price)}</p>
                  {m.blurb && <p className="mt-2 text-sm text-slate-600">{m.blurb}</p>}
                  <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-100 pt-4 text-center text-sm">
                    <div>
                      <dt className="text-xs text-slate-500">ระยะทาง</dt>
                      <dd className="font-semibold">{m.range_km ? `${m.range_km} กม.` : "-"}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">แบตเตอรี่</dt>
                      <dd className="font-semibold">{m.battery_kwh ? `${Number(m.battery_kwh)} kWh` : "-"}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">ที่นั่ง</dt>
                      <dd className="font-semibold">{m.seats ?? "-"}</dd>
                    </div>
                  </dl>
                  <a href={`?model=${encodeURIComponent(m.model)}#test-drive`} className="btn-ghost mt-5">
                    ทดลองขับรุ่นนี้
                  </a>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section id="after-sales" className="bg-slate-50">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-14 sm:grid-cols-3">
          {[
            ["รับประกันแบตเตอรี่ 8 ปี", "ลงทะเบียนผ่าน LINE ตอนรับรถ สิทธิ์ผูกกับเบอร์โทรของคุณ ไม่ต้องเก็บเอกสาร"],
            ["เตือนก่อนครบกำหนด", "พ.ร.บ. ภาษี และประกันภัย แจ้งเตือนทาง LINE ล่วงหน้า 60 วัน พร้อมใบเสนอราคาต่ออายุ"],
            ["ศูนย์บริการและเครื่องชาร์จ", "นัดเข้าศูนย์ผ่าน LINE และติดตั้ง Wallbox ที่บ้านโดยช่างที่ผ่านการรับรอง"],
          ].map(([t, d]) => (
            <div key={t}>
              <h3 className="font-bold">{t}</h3>
              <p className="mt-2 text-sm text-slate-600">{d}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="test-drive" className="mx-auto max-w-3xl px-4 py-14">
        <h2 className="text-2xl font-bold">จองทดลองขับ / สอบถาม</h2>
        <p className="mt-2 text-slate-600">ทิ้งชื่อและเบอร์ไว้ พนักงานจะโทรกลับเพื่อยืนยันเวลาภายในวันทำการ</p>
        <LeadForm models={models.map((m) => m.model)} />
      </section>

      <footer className="border-t border-slate-200">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-slate-500">
          <span>© {new Date().getFullYear()} {SHOP}</span>
          <span className="flex gap-4">
            {PHONE && <a href={`tel:${PHONE}`}>โทร {PHONE}</a>}
            {LINE_URL && <a href={LINE_URL}>LINE Official</a>}
          </span>
        </div>
      </footer>
    </div>
  );
}

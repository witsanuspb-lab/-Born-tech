"use client";

import { useEffect, useState } from "react";

/** Transparent over the dark hero, solid paper with a hairline once the page scrolls. */
export default function SiteHeader({ shop, phone }: { shop: string; phone: string }) {
  const [solid, setSolid] = useState(false);
  useEffect(() => {
    const on = () => setSolid(window.scrollY > 24);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  const tone = solid ? "text-ink" : "text-on-dark";
  return (
    <header
      className={`fixed inset-x-0 top-0 z-30 transition-colors duration-300 ${
        solid ? "border-b border-line bg-paper/95 backdrop-blur" : "border-b border-transparent bg-transparent"
      }`}
    >
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:rounded-sm focus:bg-white focus:px-3 focus:py-2 focus:text-small focus:text-ink">
        ข้ามไปที่เนื้อหา
      </a>
      <div className={`wrap flex h-16 items-center justify-between gap-3 sm:h-20 ${tone}`}>
        <a href="#top" className="min-w-0 font-display text-[15px] font-medium leading-tight tracking-wide focus-visible:rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent sm:text-[19px]">
          {(() => {
            // "ZEEKR SRINAKARIN BY PACH": on phones put "BY PACH" on its own smaller line
            const m = shop.match(/^(.*?)\s+(by\s+.+)$/i);
            if (!m) return shop;
            return (
              <>
                <span className="whitespace-nowrap">{m[1]}</span>
                <span className="block whitespace-nowrap text-[11px] tracking-[0.18em] opacity-75 sm:ml-2 sm:inline sm:text-[inherit] sm:tracking-wide sm:opacity-100">
                  {m[2]}
                </span>
              </>
            );
          })()}
        </a>
        <nav aria-label="เมนูหลัก" className="flex shrink-0 items-center gap-1 sm:gap-6">
          <a href="#models" className="hidden text-small hover:opacity-70 md:inline">รุ่นรถ</a>
          <a href="#ownership" className="hidden text-small hover:opacity-70 md:inline">บริการหลังการขาย</a>
          {phone && (
            <a href={`tel:${phone}`} className="hidden text-small hover:opacity-70 lg:inline">
              {phone}
            </a>
          )}
          <a href="#test-drive" className={`${solid ? "cta-primary" : "cta-light"} h-10 px-5`}>
            จองทดลองขับ
          </a>
        </nav>
      </div>
    </header>
  );
}

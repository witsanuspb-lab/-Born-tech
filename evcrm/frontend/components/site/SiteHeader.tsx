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
      <div className={`wrap flex h-16 items-center justify-between sm:h-20 ${tone}`}>
        <a href="#top" className="font-display text-[19px] font-medium tracking-wide focus-visible:rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
          {shop}
        </a>
        <nav aria-label="เมนูหลัก" className="flex items-center gap-1 sm:gap-6">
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

import Link from "next/link";
import { ZeekrEmblem } from "@/components/ZeekrEmblem";
import { ADMIN_NAME } from "@/lib/shop";

export const metadata = { title: { absolute: `หลังร้าน · ${ADMIN_NAME}` }, robots: { index: false } };

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative isolate min-h-screen">
      {/* the emblem as a faint watermark behind the back office; cards stay opaque so text is unaffected */}
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 flex items-center justify-center overflow-hidden">
        <ZeekrEmblem className="h-[70vmin] w-[70vmin] text-slate-900 opacity-[0.045]" />
      </div>
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur">
        <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 text-sm">
          <Link href="/admin" className="mr-2 flex items-center gap-2 font-bold tracking-wide text-slate-900">
            <ZeekrEmblem className="h-5 w-5" />
            <span>{ADMIN_NAME}</span>
          </Link>
          <Link href="/admin" className="hover:text-brand">ใกล้ครบกำหนด</Link>
          <Link href="/admin/customers" className="hover:text-brand">ลูกค้า</Link>
          <Link href="/admin/import" className="hover:text-brand">นำเข้าข้อมูล</Link>
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-4">{children}</main>
    </div>
  );
}

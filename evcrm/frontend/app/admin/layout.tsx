import Link from "next/link";

export const metadata = { title: "หลังร้าน", robots: { index: false } };

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur">
        <nav className="mx-auto flex max-w-5xl items-center gap-4 px-4 py-3 text-sm">
          <span className="font-bold text-brand">หลังร้าน</span>
          <Link href="/admin" className="hover:text-brand">ใกล้ครบกำหนด</Link>
          <Link href="/admin/customers" className="hover:text-brand">ลูกค้า</Link>
          <Link href="/admin/import" className="hover:text-brand">นำเข้าข้อมูล</Link>
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-4">{children}</main>
    </div>
  );
}

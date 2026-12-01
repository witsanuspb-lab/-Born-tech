import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: process.env.SHOP_NAME || "BORN TECH EV",
  description: "รถยนต์ไฟฟ้า ทดลองขับ และบริการหลังการขาย",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="th">
      <body className="font-sans">{children}</body>
    </html>
  );
}

import type { Metadata } from "next";
// Self-hosted fonts (no request to Google): see DESIGN.md
import "@fontsource/anuphan/300.css";
import "@fontsource/anuphan/400.css";
import "@fontsource/anuphan/500.css";
import "@fontsource/ibm-plex-sans-thai/400.css";
import "@fontsource/ibm-plex-sans-thai/500.css";
import "@fontsource/ibm-plex-sans-thai/600.css";
import "./globals.css";
import { SHOP } from "@/lib/shop";

export const metadata: Metadata = {
  title: SHOP.name,
  description: "รถยนต์ไฟฟ้า ทดลองขับ และบริการหลังการขาย",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="th">
      <body className="font-sans">{children}</body>
    </html>
  );
}

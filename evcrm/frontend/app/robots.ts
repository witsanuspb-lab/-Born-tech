import type { MetadataRoute } from "next";
import { SHOP } from "@/lib/shop";

export const dynamic = "force-dynamic"; // the domain comes from .env at run time

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/admin", "/api/", "/liff", "/line/"] },
    sitemap: `${SHOP.url}/sitemap.xml`,
    host: SHOP.url,
  };
}

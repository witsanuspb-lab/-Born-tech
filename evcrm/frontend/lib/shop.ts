/**
 * Shop facts shown on the storefront. Each one can be overridden from .env (SHOP_*);
 * an empty value in .env falls back to the default here.
 */
const env = (key: string) => (process.env[key] || "").trim();

export const SHOP = {
  name: env("SHOP_NAME") || "ZEEKR SRINAKARIN BY PACH",
  phone: env("SHOP_PHONE"),
  area: env("SHOP_PROVINCE") || "ศรีนครินทร์ กรุงเทพฯ",
  address: env("SHOP_ADDRESS") || "Zeekr House Srinakarin 47 แขวงหนองบอน เขตประเวศ กรุงเทพมหานคร 10250",
  hours: env("SHOP_HOURS"),
  // Google Maps directions to the showroom (tracking parameters removed)
  mapUrl:
    env("SHOP_MAP_URL") ||
    "https://www.google.com/maps/dir//Zeekr+House+Srinakarin+47+%E0%B9%81%E0%B8%82%E0%B8%A7%E0%B8%87%E0%B8%AB%E0%B8%99%E0%B8%AD%E0%B8%87%E0%B8%9A%E0%B8%AD%E0%B8%99+%E0%B9%80%E0%B8%82%E0%B8%95%E0%B8%9B%E0%B8%A3%E0%B8%B0%E0%B9%80%E0%B8%A7%E0%B8%A8+%E0%B8%81%E0%B8%A3%E0%B8%B8%E0%B8%87%E0%B9%80%E0%B8%97%E0%B8%9E%E0%B8%A1%E0%B8%AB%E0%B8%B2%E0%B8%99%E0%B8%84%E0%B8%A3+10250/@13.6950761,100.653445,14z/data=!4m8!4m7!1m0!1m5!1m1!1s0x311d61000ddc5803:0xb1334c96e6e9e50f!2m2!1d100.6475702!2d13.6979377",
  lineUrl: env("LINE_ADD_URL"),
  facebookUrl: env("SHOP_FACEBOOK_URL") || "https://www.facebook.com/people/ZEEKR-Srinakarin-by-Pach/61557438724320/",
  // public address of the site, for canonical links, the sitemap and search engines
  url: (env("SITE_URL") || (env("DOMAIN") && env("DOMAIN") !== "localhost" ? `https://${env("DOMAIN")}` : "http://localhost:3000")).replace(/\/$/, ""),
};

/** Google Search Console ownership check (HTML tag method). Public by design: it is in every page. */
export const GOOGLE_SITE_VERIFICATION = env("GOOGLE_SITE_VERIFICATION") || "qZ5JEBoFP-r57kpjmeSkmMf0Vvi7TPap6vO5su-MPCA";

/** Name on the back office (หลังร้าน); the storefront keeps SHOP.name. */
export const ADMIN_NAME = "ZEEKR BY BORNTECH";

/**
 * What search engines read about the shop: title, description and schema.org data.
 * Google shows a showroom for "ZEEKR ศรีนครินทร์" / "zeekr near me" from this plus
 * the Google Business Profile, so keep the name, address and phone identical in both.
 */
import type { Model } from "@/components/site/catalog";
import { SHOP } from "@/lib/shop";

const DEFAULT_ADDRESS = "Zeekr House Srinakarin 47 แขวงหนองบอน เขตประเวศ กรุงเทพมหานคร 10250";

export function modelNames(models: Model[]) {
  const names = models.map((m) => m.name);
  return names.length ? names : ["ZEEKR 009", "ZEEKR X", "ZEEKR 7X"];
}

export function seoTitle(models: Model[]) {
  const short = modelNames(models).map((n, i) => (i === 0 ? n : n.replace(/^ZEEKR\s+/i, ""))).join(" · ");
  return `ZEEKR ศรีนครินทร์ โชว์รูม ทดลองขับ ${short} | ${SHOP.name}`;
}

export function seoDescription(models: Model[]) {
  return (
    `โชว์รูม ZEEKR ศรีนครินทร์ (${SHOP.address}) ดูรถตัวจริงและจองทดลองขับ ${modelNames(models).join(", ")} ` +
    `พร้อมไฟแนนซ์ ประกันภัย และดูแลหลังการขาย เตือน พ.ร.บ. ภาษี ประกัน ทาง LINE`
  );
}

/** Latitude/longitude from the Google Maps link (…!1d<lng>!2d<lat>), if it has them. */
function geo(mapUrl: string) {
  const m = mapUrl.match(/!1d(-?[\d.]+)!2d(-?[\d.]+)/);
  return m ? { "@type": "GeoCoordinates", latitude: Number(m[2]), longitude: Number(m[1]) } : undefined;
}

export function dealerJsonLd(models: Model[]) {
  const address =
    SHOP.address === DEFAULT_ADDRESS
      ? {
          "@type": "PostalAddress",
          streetAddress: "Zeekr House Srinakarin 47",
          addressLocality: "แขวงหนองบอน เขตประเวศ",
          addressRegion: "กรุงเทพมหานคร",
          postalCode: "10250",
          addressCountry: "TH",
        }
      : { "@type": "PostalAddress", streetAddress: SHOP.address, addressCountry: "TH" };
  const image = models.flatMap((m) => m.photos.map((p) => new URL(p.src, SHOP.url).href)).slice(0, 6);
  const data: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "AutoDealer",
    "@id": `${SHOP.url}/#dealer`,
    name: SHOP.name,
    alternateName: ["ZEEKR ศรีนครินทร์", "ZEEKR Srinakarin", "Zeekr House Srinakarin"],
    description: seoDescription(models),
    url: `${SHOP.url}/`,
    logo: `${SHOP.url}/icon.png`,
    image: image.length ? image : undefined,
    telephone: SHOP.phone || undefined,
    address,
    geo: geo(SHOP.mapUrl),
    hasMap: SHOP.mapUrl,
    areaServed: ["ศรีนครินทร์", "บางนา", "ประเวศ", "กรุงเทพมหานคร", "สมุทรปราการ"],
    brand: { "@type": "Brand", name: "ZEEKR" },
    // the shop's own pages elsewhere: tells Google the website and the Facebook page are the same shop
    sameAs: [SHOP.facebookUrl, SHOP.lineUrl].filter(Boolean),
    makesOffer: models.map((m) => ({
      "@type": "Offer",
      itemOffered: {
        "@type": "Car",
        name: m.name,
        brand: { "@type": "Brand", name: m.brand || "ZEEKR" },
        description: m.tagline || undefined,
        image: m.photos[0] ? new URL(m.photos[0].src, SHOP.url).href : undefined,
        fuelType: "Electric",
      },
    })),
  };
  // JSON.stringify drops the undefined fields; "<" is escaped so the data can never close the script tag
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

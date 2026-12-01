export type Trim = {
  id: number;
  brand: string | null;
  model: string;
  variant: string | null;
  tagline: string | null;
  price: string | null;
  range_km: number | null;
  range_standard: string | null;
  battery_kwh: string | null;
  power_hp: number | null;
  accel_s: string | null;
  drivetrain: string | null;
  wheel_in: number | null;
  seats: number | null;
  image_url: string | null;
  blurb: string | null;
  brochure_url: string | null;
  source_url: string | null;
  photos: Photo[] | null;
};

export type Photo = { src: string; alt: string };

export type Model = {
  key: string;
  brand: string | null;
  name: string;
  tagline: string | null;
  image: string | null;
  brochure: string | null;
  source: string | null;
  photos: Photo[];
  trims: Trim[];
};

/** Catalog rows are trims; group them into models in catalog order. */
export function groupModels(rows: Trim[]): Model[] {
  const out: Model[] = [];
  for (const t of rows) {
    const key = `${t.brand ?? ""}|${t.model}`;
    let m = out.find((x) => x.key === key);
    if (!m) {
      m = { key, brand: t.brand, name: t.model, tagline: t.tagline, image: null, brochure: null, source: null, photos: [], trims: [] };
      out.push(m);
    }
    m.trims.push(t);
    m.image ||= t.image_url;
    m.brochure ||= t.brochure_url;
    m.source ||= t.source_url;
    m.tagline ||= t.tagline;
    if (!m.photos.length && t.photos?.length) m.photos = t.photos;
  }
  return out;
}

const num = (v: string | number | null) => (v == null ? null : Number(v));

/** Headline numbers for a model: best range, quickest 0-100, most power. */
export function headline(m: Model) {
  const pick = (f: (t: Trim) => number | null, best: (a: number, b: number) => number) => {
    const vals = m.trims.map(f).filter((v): v is number => v != null);
    return vals.length ? vals.reduce((a, b) => best(a, b)) : null; // not reduce(best): it would pass index + array too
  };
  return {
    range: pick((t) => t.range_km, Math.max),
    rangeStd: m.trims.find((t) => t.range_standard)?.range_standard ?? null,
    accel: pick((t) => num(t.accel_s), Math.min),
    power: pick((t) => t.power_hp, Math.max),
    seats: [...new Set(m.trims.map((t) => t.seats).filter(Boolean))].sort((a, b) => Number(a) - Number(b)).join(" / ") || null,
    fromPrice: pick((t) => num(t.price), Math.min),
  };
}

export const baht = (v: number) => `${new Intl.NumberFormat("th-TH").format(v)} บาท`;

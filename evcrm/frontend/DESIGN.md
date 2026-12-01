# DESIGN.md — evcrm storefront

Direction: **quiet premium automotive.** Near-black and warm off-white, large light-weight
headings, lots of space, hairline borders instead of shadows, one teal accent kept from the
existing brand. The car (photo or name) carries the page, so the UI stays out of the way.

Not based on studied reference sites: no reference library was connected when this was written.

Applies to customer pages: `/` (storefront), the lead form, `/liff/register`.
The admin (`/admin`) keeps its own classes (`.btn-*`, `.input`, `.card`) and only inherits the fonts;
`brand` stays as an alias of `accent` for it.

## Color

All tokens live in `tailwind.config.ts` (`colors`) and as CSS variables in `app/globals.css`.
Contrast is measured against the background it is used on.

| Token | Value | Role | Contrast |
|---|---|---|---|
| `ink` | `#0E1113` | Main text on light; hero, model cards and footer backgrounds; primary button fill on light | 17.5:1 on paper |
| `paper` | `#F7F6F3` | Page background (warm off-white) | — |
| `surface` | `#FFFFFF` | Cards, inputs, form panel | — |
| `muted` | `#6B675F` | Secondary text, labels, captions on light | 5.2:1 on paper |
| `line` | `#E2DFD8` | Hairline dividers and card borders (decorative) | — |
| `line-strong` | `#8A857C` | Input and checkbox borders (must be visible) | 3.7:1 on white |
| `on-dark` | `#F2F0EB` | Text on ink | 16.6:1 |
| `on-dark-muted` | `#A3A099` | Secondary text on ink | 7.3:1 |
| `accent` | `#0F766E` | Links, focus rings, selected states, small highlights. Never large fills | 5.5:1 on white |
| `accent-on-dark` | `#5EC9B8` | Accent used on ink (links, focus rings in dark sections) | 9.5:1 on ink |
| `success` | `#15803D` | Form sent, registration done | |
| `warning` | `#B45309` | "Estimated date" notices | |
| `error` | `#B42318` | Form errors | 6.6:1 on white |

Rules: one accent only; no gradients except the dark photo placeholder; no gradient text.
The site has **no dark mode**: dark sections (hero, model cards, footer) are fixed design, not a theme.

## Typography

Self-hosted from npm (`@fontsource/*`), no request to Google at build or run time.

| Family | Token | Use | Why |
|---|---|---|---|
| Anuphan | `font-display` | Headings, model names, large numbers | Loopless modern Thai with clean Latin; reads automotive and contemporary |
| IBM Plex Sans Thai | `font-sans` | Body, forms, buttons, admin | Looped Thai: more readable for long text and for older customers |

Thai stacks tone marks above and vowels below the line, so line heights are looser than Latin norms.

| Name | Size / line height | Weight | Use |
|---|---|---|---|
| `display` | 64px / 1.15 (mobile 40px) | Anuphan 300 | Hero headline |
| `h2` | 44px / 1.2 (mobile 32px) | Anuphan 300 | Section headings |
| `h3` | 26px / 1.3 | Anuphan 500 | Model names, form heading |
| `stat` | 30px / 1.2 | Anuphan 400 | Spec numbers (range, battery) |
| `lead` | 19px / 1.7 | Plex 400 | Intro paragraphs |
| `body` | 17px / 1.7 | Plex 400 | Default text |
| `small` | 15px / 1.6 | Plex 400/500 | Labels, buttons, captions |
| `eyebrow` | 13px / 1.4, tracking 0.08em | Plex 500 | Small label above a heading |

Body text measure: max 65ch.

## Spacing

Tailwind's 4px scale, nothing off-scale.
Section padding: 128px desktop (`py-32`) / 80px mobile (`py-20`).
Content width: 1200px (`max-w-content`), side gutter 20px mobile / 32px desktop.
Form width: 640px.

## Shape and depth

| Token | Value | Use |
|---|---|---|
| `rounded-sm` | 4px | Inputs, cards, image frames |
| `rounded-full` | pill | Buttons and segmented choices only |

No drop shadows. Depth comes from the ink/paper contrast and 1px `line` borders.
The sticky header gets a hairline bottom border once the page scrolls.

## Components

- **Primary button** (`.cta-primary`): pill, ink fill, white text, 48px tall, 15px medium.
  Hover: `#2A2E31`. On dark sections use `.cta-light` (white fill, ink text).
- **Secondary button** (`.cta-secondary`, `.cta-secondary-dark` on ink): pill, 1px border (`ink` on light, `on-dark` on dark), transparent.
- **Quiet link** (`.link`): text with an underline offset 4px, accent color.
- **Focus**: 2px `accent` ring with 2px offset (`accent-on-dark` on ink) on every interactive element.
- **Disabled**: 40% opacity, no hover change.
- **Input** (`.field`): 52px tall, white, 1px `line-strong` border, 4px radius, label above in `small` medium.
  Focus: border and ring `accent`. Error text in `error` below the field.
- **Segmented choice**: pills; selected = ink fill with white text.
- **Model card**: ink background, photo or placeholder 16:10, name in `h3` Anuphan, price, three
  spec numbers in `stat` separated by hairlines, a secondary button. No shadow.
- **Navigation**: transparent over the hero (light text), solid paper after scroll; logo text left,
  2–3 links and the primary action right. Mobile keeps only the logo and the primary action.
- **Footer**: ink, two columns (shop / contact), `on-dark-muted` small text.

## Imagery and icons

- Car photography is what makes this look premium. Use real photos of the models sold:
  3:2 or 16:10, studio or clean outdoor background, the car large in the frame, same angle
  for every model card. Until there are photos, cards show a dark studio-style placeholder
  with the model name.
- Icons: none on the storefront. Numbers and words do the work. No emoji.

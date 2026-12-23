# Reachly — landing page

The marketing site for **Reachly**, an open-source, self-hosted AI outbound engine.
One page: a painted blue-sky hero with a floating product preview, six feature
blocks, the six-stage outbound workflow, provider integrations, self-hosting,
infrastructure economics, an FAQ, and an oversized footer wordmark.

## Stack

- Next.js 16.5.1 (App Router, Cache Components) with React 19
- TypeScript and Tailwind CSS v4 — design tokens live in `src/app/globals.css`
- Motion 15 and Lenis for entrance and scroll motion, both skipped under
  `prefers-reduced-motion`
- Geist and Geist Mono via `next/font/google`, Lucide icons

## Run locally

```bash
npm install
npm run dev
```

Open http://localhost:3000.

```bash
npm run build     # production build (the page is fully prerendered)
npm run start     # serve the build
npx tsc --noEmit  # type check
npx eslint .      # lint
```

## Structure

```
src/app/globals.css       palette, typography and section styles
src/app/page.tsx          section composition
src/components/           one component per section, plus the product preview
src/components/motion/    MotionConfig + Lenis provider and the reveal primitive
src/lib/data.ts           copy, fixture records, workflow stages, ledger, FAQ
src/lib/site.ts           brand constants, navigation and footer links
public/images/            painted hero sky and the closing cloud band
```

Styling follows the approved canvas design: the palette is `#1475E8` blue,
`#DCEBFF` light blue, `#F7F8FA` ground and `#17243A` ink, and the display face is
Geist at a fixed scale. Section classes are named after the design
(`.hero`, `.dash`, `.card-a` … `.card-f`, `.rail`, `.ledger`, `.wordmark`) so the
code and the design stay easy to compare.

## Content notes

- **The product screens are illustrative.** They are HTML mockups, not
  screenshots of a running application. The fixture is consistent across the
  page: campaign `O-1 · Founders`, 386 companies = 298 verified + 46 uncertain +
  42 invalid, 118 contacted.
- **No invented proof.** There are no customer logos, testimonials or
  performance statistics anywhere on the page.
- **Placeholder links.** Every GitHub and setup link points at
  `https://github.com/reachly`. Update `githubHref`, `licenseHref`,
  `issuesHref` and `setupHref` in `src/lib/site.ts` once the repository exists.
- **Primary CTA.** "Get started" scrolls to the pricing section
  (`primaryCtaHref = "#pricing"`). Point it at a hosted signup or install guide
  when one is available.

## Accessibility

Semantic landmarks and headings throughout, a visible skip link, keyboard
support for the workflow tabs (arrow keys) and the FAQ accordion, focus styles on
every control, and the product preview exposed to assistive technology as a
single labelled image.

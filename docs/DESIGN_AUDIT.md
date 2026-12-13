# Design audit

The web report was built against two checks:

- **Taste Skill** (`Leonxlnx/taste-skill`, skill `design-taste-frontend`, script `consistency.mjs`), run on all four screens at 1440px and 390px.
- **Lighthouse**, run on all four screens on both the mobile and desktop presets.

## Lighthouse

The app was served by `agentcheck serve`, which gzips responses. Lighthouse used its default throttling: slow 4G and a 4× CPU slowdown on mobile.

| Screen | Preset | Performance | Accessibility | Best practices | SEO | LCP | CLS |
|---|---|---|---|---|---|---|---|
| Overview | mobile | 97 | 100 | 100 | 100 | 2.6 s | 0 |
| Overview | desktop | 100 | 100 | 100 | 100 | 0.6 s | 0.002 |
| Scenarios | mobile | 98 | 100 | 100 | 100 | 2.4 s | 0.001 |
| Scenarios | desktop | 100 | 100 | 100 | 100 | 0.5 s | 0 |
| Trace | mobile | 98 | 100 | 100 | 100 | 2.4 s | 0 |
| Trace | desktop | 100 | 100 | 100 | 100 | 0.5 s | 0 |
| Compare | mobile | 97 | 100 | 100 | 100 | 2.6 s | 0 |
| Compare | desktop | 100 | 100 | 100 | 100 | 0.6 s | 0 |

The targets were accessibility 95+ and performance 90+.

SEO first scored 91 because `/robots.txt` fell through to the app. A real `robots.txt` was added and SEO now scores 100.

Fixes that came from Lighthouse:

- **Layout shift (CLS 0.45 → 0).** The scrollbar appearing when the data loaded moved the whole page, and the footer jumped down once content arrived. Fixed with `scrollbar-gutter: stable` and a full-height main area.
- **Payload.** Added gzip to the server. The app bundle is 92 KB on the wire.

## Taste Skill

### Fixed

| Check | Finding | Fix |
|---|---|---|
| text-contrast | Meta lines in the light grey ink were 5.4:1, below 7:1 for body text | Moved body and meta text to the darker ink. Status text was darkened. |
| text-contrast | Amber notes in the trace were 6.0:1 on their tint | Notes are now in the main ink with a coloured left rule. |
| body-size | Running notes at 14px | Notes and explanations are set at 16px. |
| heading-scale | Headline and panel titles were too close in size | The headline is the figure itself (48px) above a plain label. |
| heading-scale | Trace step titles were 1.23× smaller than panel titles | Step titles are labels inside an ordered list, not headings. |
| tap-size | Buttons, sort headers and links under 44px on phones | 44px targets on mobile through a `.tap` hit area and `h-11` controls. |
| button-contrast, nav | The active nav item was a filled pill | It is now a 2px underline, and the tab keeps its text colour. |
| container-edges, split-pair | Columns didn't share a grid | All screens use one 12-column grid inside one wrap (1216px max). |
| cut-text | JSON in the trace was clipped by a scroll box | Tool payloads wrap and show in full. |
| orphan | One-word last lines | `text-wrap: pretty`, and dates are kept with their labels by no-break spaces. |
| share-meta | No social preview | Open Graph and Twitter tags, plus a 1200×630 preview image. |
| hover | The logo didn't respond to the pointer | Added a background and colour change. |
| mobile header | The nav overflowed at 390px | The wordmark hides on phones and the logo hides under 360px. |

### Not applicable to a dashboard

Taste Skill is written for marketing landing pages. Several of its checks test landing-page structure: a full-screen hero, one h2 per section, a closing call to action, and photographs or illustrations in every section. AgentCheck is a data report, and following those rules would make it worse. These checks were reviewed screen by screen and left as they are:

| Check | Why it doesn't apply |
|---|---|
| section-height, one-section, hero-screen, one-heading | The page is panels of data, not full-height sections with one heading each. |
| cta, copy-headline, copy-length | There is nothing to sell. Headings are names of things, like a scenario title or "v2.1 vs v2.0". |
| no-visual, text-only, card-visual, visual-empty, photo-credit | The visuals are the data: a chart, status icons and tables. There are no photographs. |
| links | The checker reads hash routes (`#/runs/…`) as links to missing anchors. They are client-side routes and all resolve. |
| row-lines | The KPI grid sits inside a padded panel by design, so its items start at the panel's padding, not the page edge. |
| fold-card, fold-cut, fold-action | Long tables and traces scroll. Cutting them to fit the fold would hide data. |
| stranded-action | "Compare with baseline" sits at the top right of its header, which is where people look for a page action in a data app. |
| moment-none, copy-buttons, copy-headings | Landing-page copy rules. Buttons say what they do, such as "Run 4" or "Compare with baseline". |

### Still open

- **hover (WARN).** The checker still reports that the logo link looks the same when hovered. In a browser it changes background and colour. The checker samples it after a 450ms wait and may be missing the transition. This needs a manual check after deploy.

## Landing page

The site's home page (`/`) is a real landing page, so Taste Skill's landing rules apply to it. The report moved to `/demo`.

Fixed after the first audit:

- **Overflow at 390px.** The page was 539px wide: code blocks and the table pushed their grid columns. Grid columns now shrink, code wraps, and the table drops the cost column on phones.
- **Contrast.** The table caption and note were moved to the darker ink.
- **Focus rings faded in.** Transitions now cover colours only.
- **Footer links under 44px on phones.** Fixed.
- **Card visuals and nesting.** Each scenario type now shows a real fragment of the data it plants, and the cards are open columns instead of boxes in boxes.
- **Headings.** Balanced wrapping, so no one-word last lines.

Left as they are, with reasons:

- *section-height, one-section, hero-screen, one-heading.* These ask for every section to be exactly one screen tall. The sections here are sized to their content.
- *container-edges.* The screenshots include a 15px scrollbar gutter, so the margins read 105px and 120px. In a browser they are equal.
- *copy-headings, nav-labels.* Headings say what a section shows ("Averages hide the scenario you just broke") rather than naming the product in each one.
- *section-air.* Table rules are kept because they make the rows readable.

## Rules the screens follow

- Neutral greys and one accent (teal `#0a7ea4` light, `#38a9c8` dark). Both were checked with a palette validator for contrast and colour-blind separation.
- Green, amber and red are used only for status, and always with an icon and a word.
- One type family (IBM Plex Sans) with tabular numbers. Plex Mono is used only for ids, traces and JSON.
- An 8px grid.
- Every number has a label and a unit.
- Designed loading, empty, error and not-found states.
- Light and dark themes. The app follows the system theme until the user picks one.
- Keyboard navigable, with a skip link, visible focus and `aria-sort` on sortable tables.
- Reduced motion is respected.

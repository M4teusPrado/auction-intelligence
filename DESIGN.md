---
name: Auction Intelligence
description: Mesa de análise de imóveis de leilão, com cada fato acompanhado da sua prova.
colors:
  papel-registro: "#F3F0E8"
  folha-limpa: "#FBFAF6"
  linha-de-livro: "#E2DDD0"
  linha-de-livro-forte: "#C9C2B0"
  tinta-de-cartorio: "#16181D"
  tinta-secundaria: "#44484F"
  tinta-apagada: "#6B6F77"
  indigo-selo: "#3A4270"
  indigo-selo-escuro: "#2C3357"
  indigo-selo-claro: "#E3E5EF"
  bronze-lacre: "#8C6A4A"
  bronze-lacre-claro: "#F1E7DA"
  verde-deferido: "#12724A"
  verde-deferido-escuro: "#0C5A39"
  verde-deferido-claro: "#DCEEE3"
  ambar-ressalva: "#7A4B00"
  ambar-ressalva-fundo: "#FFF0C2"
  ambar-ressalva-borda: "#E8B93A"
  vermelho-indeferido: "#C23B2B"
  vermelho-indeferido-fundo: "#FBEAE7"
  grafite-lateral: "#16181D"
typography:
  display:
    fontFamily: "Newsreader, Georgia, 'Times New Roman', serif"
    fontSize: "34px"
    fontWeight: 500
    letterSpacing: "-0.015em"
  headline:
    fontFamily: "Inter, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
    fontSize: "23px"
    fontWeight: 650
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Inter, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
    fontSize: "15.5px"
    fontWeight: 600
  body:
    fontFamily: "Inter, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Inter, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
    fontSize: "11px"
    fontWeight: 650
    letterSpacing: "0.06em"
  numeral:
    fontFamily: "'JetBrains Mono', ui-monospace, 'SF Mono', Consolas, monospace"
    fontSize: "32px"
    fontWeight: 800
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
rounded:
  folha: "3px"
  controle: "6px"
  pilula: "999px"
spacing:
  sp-1: "4px"
  sp-2: "8px"
  sp-3: "12px"
  sp-4: "16px"
  sp-5: "20px"
  sp-6: "24px"
components:
  button-primary:
    backgroundColor: "{colors.indigo-selo}"
    textColor: "{colors.folha-limpa}"
    rounded: "{rounded.controle}"
    padding: "8px 14px"
    height: "38px"
  button-primary-hover:
    backgroundColor: "{colors.indigo-selo-escuro}"
  button-secondary:
    backgroundColor: "{colors.folha-limpa}"
    textColor: "{colors.tinta-de-cartorio}"
    rounded: "{rounded.controle}"
    padding: "8px 14px"
    height: "38px"
  button-text:
    textColor: "{colors.indigo-selo-escuro}"
    rounded: "{rounded.controle}"
    padding: "6px 8px"
  button-confirm:
    backgroundColor: "{colors.verde-deferido}"
    textColor: "{colors.folha-limpa}"
    rounded: "{rounded.controle}"
  field:
    backgroundColor: "{colors.folha-limpa}"
    textColor: "{colors.tinta-de-cartorio}"
    rounded: "{rounded.controle}"
    padding: "8px 10px"
  card:
    backgroundColor: "{colors.folha-limpa}"
    rounded: "{rounded.folha}"
    padding: "12px 16px"
  chip-ok:
    backgroundColor: "{colors.verde-deferido-claro}"
    textColor: "{colors.verde-deferido-escuro}"
    rounded: "{rounded.folha}"
    padding: "1px 9px"
  chip-alerta:
    backgroundColor: "{colors.ambar-ressalva-fundo}"
    textColor: "{colors.ambar-ressalva}"
    rounded: "{rounded.folha}"
    padding: "1px 9px"
  pill-filtro:
    backgroundColor: "{colors.folha-limpa}"
    textColor: "{colors.tinta-de-cartorio}"
    rounded: "{rounded.pilula}"
    padding: "3px 10px"
  pill-filtro-ativo:
    backgroundColor: "{colors.verde-deferido-claro}"
    textColor: "{colors.verde-deferido-escuro}"
---

# Design System: Auction Intelligence

## Overview

**Creative North Star: "Cartório moderno"**

The system takes the seriousness of a property registry office (matrícula, carimbo, a signature that vouches for every line) and translates it into a fast, quiet screen. Warm paper backgrounds, ink-coloured text and rulings that look like ledger lines carry the registry's authority. An indigo "selo" (seal) marks the one decision on each screen, and bronze is kept for the seal of the brand itself. Every number is set in a typewriter-like mono, because in a registry, figures are copied exactly, never approximated.

It is an Operate surface. A professional screens hundreds of listings a day, so density and scannability come first, and the registry metaphor shows in precise details, not decoration. A fact always sits next to its proof (an excerpt, a page, a date), and a hypothesis is always marked as one. The user has set the direction for interaction: **soft and modern, with gentle interactions, purposeful motion and very soft shadows**. The registry gives the structure; softness gives the touch.

**Key Characteristics:**
- Warm paper, ink and ledger lines, never stark white on grey.
- One indigo seal per screen for the main decision. Green means "deferido" (favourable or confirmed), amber means "ressalva" (caveat), red means "indeferido".
- Numbers in tabular mono. Editorial page titles in Newsreader serif. Everything else in Inter.
- Nearly square sheets (3px), softer controls (6px), round filter pills.
- Soft, short, purposeful motion and barely-there shadows, with depth carried mainly by layers of paper and lines.

## Colors

A warm, low-saturation registry palette in which colour is a verdict, not a decoration.

### Primary
- **Índigo selo** (indigo-selo): the seal of decision. Used for the primary button ("Analisar", "Próximo"), the selected tab, focus rings and progress bars. Its darker variant (indigo-selo-escuro) is used for hover and link text, and the light tint (indigo-selo-claro) for soft selection backgrounds and counters.

### Secondary
- **Bronze lacre** (bronze-lacre): the wax seal of the brand. Used for the logo letter's frame, section icons in filter headers and editorial accents. It never marks an action.

### Tertiary (status verdicts)
- **Verde deferido** (verde-deferido): favourable or confirmed. Discount levels on cards, "Aceita financiamento" chips, active payment filter pills and confirmed AI suggestions.
- **Âmbar ressalva** (ambar-ressalva, on ambar-ressalva-fundo with ambar-ressalva-borda): caveats such as "Só à vista", "Saiu da lista" or a data alert. A caveat is never an error.
- **Vermelho indeferido** (vermelho-indeferido on vermelho-indeferido-fundo): discard and real errors only.

### Neutral
- **Papel de registro** (papel-registro): the page background.
- **Folha limpa** (folha-limpa): sheets laid on the page, such as cards, panels and fields.
- **Linha de livro** (linha-de-livro / linha-de-livro-forte): ruled dividers and borders. The stronger line is used for inputs and section rules.
- **Tinta de cartório / secundária / apagada** (tinta-de-cartorio, tinta-secundaria, tinta-apagada): three ink strengths, for primary text, supporting text and labels or metadata.
- **Grafite lateral** (grafite-lateral): the dark navigation rail, the only dark surface in the system.

### Named Rules
**The Verdict Rule.** Colour carries meaning, not mood. Green, amber and red only appear when they state a verdict about the property or the data. Indigo only appears on the main decision and on focus.

**The One Seal Rule.** Each screen has at most one filled indigo button. Everything else is secondary, text or a pill.

## Typography

**Display Font:** Newsreader (with Georgia)
**Body Font:** Inter (with the system sans stack)
**Label/Mono Font:** JetBrains Mono (with ui-monospace)

**Character:** The serif lends the registry's formality to page titles and to the brand. Inter does the work. The mono turns every figure into a copied, verifiable record.

### Hierarchy
- **Display** (Newsreader 500, 34px, -0.015em): page titles of the editorial header ("Fila de oportunidades", "Coletas") and brand marks only.
- **Headline** (Inter 650, 23px, -0.01em): the property's city on the ficha header and review titles.
- **Title** (Inter 600, 15.5px): the location line on cards and block titles inside panels.
- **Body** (Inter 400, 15px, line-height 1.45): descriptions, explanations and excerpts. Excerpts used as proof are set in italic inside quotation marks.
- **Label** (Inter 650, 11–12.5px, 0.04–0.06em, uppercase): field labels, category, data captions ("PREÇO NA CAIXA", "ÁREA TOTAL").
- **Numeral** (JetBrains Mono 800, 26–36px, tabular): prices and counters. Smaller figures in tables and data lists also use the mono at body size.

### Named Rules
**The Copied Figure Rule.** Any money, area, date, count or document number is set in tabular mono. Prose is never mono, and figures are never serif.

## Layout

The app is a fixed dark navigation rail (168px) beside a centred work column capped at 1320px. The list view is a stack of horizontal property cards with clear gaps between them, filters in a top bar of pills with dropdown panels, and quick payment pills next to the search. The ficha is a four-step tab sequence (O imóvel → Investigar → Simular → Decidir). Investigar becomes two columns when a document is opened: the checklist on the left and the pdf.js reader on the right. The reader opens only on request and becomes a full-screen overlay below 1100px.

Spacing follows a 4px scale (sp-1 to sp-6). Cards use 12px by 16px padding, panels use 24px (16px on mobile), and filter groups are separated by 12px rules. Below 640px, grids collapse to one column, the filters become a drawer, and the side gutter is 16px.

## Elevation & Depth

Depth comes mainly from **layered paper**: folha-limpa sheets with a thin linha-de-livro border, laid on papel-registro. Shadows are reserved for things that float above the page: filter dropdowns, the side drawer, toasts, the tour, the review dialog and the PDF sheet.

The user's direction is **very soft shadows**. New and refined components should use the soft vocabulary below, which is low in opacity, wide and warm-tinted. Some of the incumbent floating layers (0.2 to 0.35 opacity) are heavier than that direction and should be softened when touched.

### Shadow Vocabulary
- **Sopro** (`box-shadow: 0 1px 2px rgba(22,24,29,.04), 0 2px 8px rgba(22,24,29,.04)`): resting lift for a card on hover or a selected sheet. Target direction.
- **Suspenso** (`box-shadow: 0 10px 28px rgba(22,24,29,.12)`): dropdown panels and popovers. Incumbent.
- **Gaveta** (`box-shadow: 4px 0 24px rgba(22,24,29,.14)`): the mobile filter drawer. Incumbent.
- **Diálogo** (`box-shadow: 0 20px 60px rgba(22,24,29,.18)`): the review dialog and modal layers. Softened target; the incumbent value is .30.

### Named Rules
**The Paper-First Rule.** A resting surface gets a border, not a shadow. A shadow appears only when something floats above the page or responds to the pointer, and it should never be heavier than Suspenso.

## Shapes

Sheets are nearly square (3px corners), echoing paper and forms: cards, panels, chips and the ficha tabs. Interactive controls are a little softer (6px), so they read as touchable: buttons and fields. Filters and counters are full pills (999px). Cards carry a 4px left rule whose shade of green encodes the discount level, which works like a margin note on a registry page.

## Components

### Buttons
Quiet and exact. The seal is used once per screen.
- **Shape:** softly squared (6px), minimum height 38px.
- **Primary:** indigo-selo fill with light text, 8px by 14px padding. It darkens to indigo-selo-escuro on hover.
- **Secondary:** folha-limpa with a linha-de-livro-forte border and ink text. On hover the background warms slightly.
- **Text:** indigo-selo-escuro text with no border. On hover it gets an indigo-selo-claro wash.
- **Confirm (decision step):** verde-deferido fill. Discard uses an outline in vermelho-indeferido and fills with the red wash on hover.
- **Focus:** a 3px indigo ring offset by 2px on every interactive element.
- **Motion (direction):** colour transitions of 120–160ms with ease-out. Pressing makes the button sink by 1px. Hover never changes the layout.

### Chips
- **Style:** small tinted labels (3px, 1px by 9px padding, 12.5px, weight 550). "Etiqueta-ok" uses the green wash, "etiqueta-alerta" the amber wash with its border, and "etiqueta-neutra" a dashed line for "não informado".
- **State:** chips state a fact. They are not clickable, except citation chips ("p.4"), which open the document at that page.

### Pills (filters)
- **Style:** round outline pills on folha-limpa with a muted count.
- **State:** active pills fill with the green wash and bold text. The hidden checkbox keeps a visible focus ring.

### Cards / Containers
- **Corner Style:** 3px.
- **Background:** folha-limpa on papel-registro, with a linha-de-livro border.
- **Shadow Strategy:** none at rest. On hover, the Sopro shadow (direction).
- **Border:** 1px, plus the 4px discount rule on the left of property cards.
- **Internal Padding:** 12px by 16px for cards, 24px for panels.

### Inputs / Fields
- **Style:** folha-limpa with a 1px linha-de-livro-forte stroke and 6px corners, 8px by 10px padding.
- **Focus:** the indigo focus ring with no offset.
- **Disabled:** 50% opacity.

### Navigation
- **Rail:** a grafite-lateral column with the bronze-framed serif "A" monogram, the serif product name, light navigation items and an italic serif tagline. The active item gets a bronze left rule.
- **Funnel tabs:** label plus a large mono count. The selected tab gets an indigo underline (3px).

### Motion
Soft, short and always meaningful. Arrivals decelerate (`cubic-bezier(.16, 1, .3, 1)`), exits are faster and accelerate. With `prefers-reduced-motion`, spatial movement goes away, while opacity and colour feedback stay.
- **Carimbo (signature moment):** after the server confirms "Depois" or "Descartado", a mono uppercase stamp lands on the card (180ms, slight rotation), and then the card folds away (200ms) so the cards below slide up. The card that arrives under the pointer ignores clicks for 350ms.
- **Cascade:** the first 8 cards of a list, and the ficha's header, tabs and first blocks, enter with a 340ms fade-and-rise, 35ms apart. Elements already on screen never replay it.
- **Counters:** a funnel number that changes drops into place and glows indigo for an instant (520ms).
- **Confirmation:** a checklist line that was just recorded flashes the verde-deferido wash and dissolves (900ms). A payment pill gives a soft 6% "toque" when toggled.
- **Layers:** dropdowns enter from 4px above (200ms). The undo toast rises 12px on entry and drops on exit (160ms). Panels in the ficha fade in on step change (180ms).
- **Hover:** the arrow inside "Analisar" advances 3px while the button itself stays still.
- **Step indicator:** the ficha has a single indigo underline that slides between steps (320ms) and follows the tabs' real width, including when the PDF reader widens the ficha.
- **Marca-texto:** a cited excerpt in the PDF reader is swept in left to right, segment by segment (420ms each, 60ms apart), after a smooth scroll to it. A redraw (zoom or resize) shows it already marked.
- **Simulation figures:** profit and maximum bid count from the previous value to the new one (380ms, decelerating) and glow indigo-selo-claro for a moment. Figures with no previous value simply appear.

### Data visuals (real data only)
Every visual is drawn from a fact the base already holds; none is decoration. No photos (the collection does not keep them), so the type icon is the card's visual anchor.
- **Portal marks:** each source's real favicon (downloaded once, embedded as data URI), 14px with 3px corners, next to the source name in cards, the Fonte filter and Coletas. Never redrawn.
- **Type tile:** 40px rounded square with a line icon per category, tinted from the system families (indigo apartamento, bronze casa, verde terreno/rural, âmbar comercial, neutral outros).
- **Coverage strip:** under the Fila title, unique properties per portal as one proportional bar plus a legend with marks, counts and shares, and the number of grouped repeats.
- **Payment strip / tiles:** Financiamento, FGTS and Parcelado are always shown with their state (✓ aceita, ✕ não aceita, ! fontes divergem, dashed "não informado"). In the ficha they become four tiles side by side, with the proof excerpts under them.
- **Discount ruler:** a 76px bar under the discount showing the minimum bid as a share of the source's valuation.
- **Praça trail:** the praças in order with a bronze "Hoje" diamond between them; past praças grey and struck through, the next one indigo with a days-left chip (âmbar ≤10 days, vermelho ≤3).
- **Price history:** a step chart of recorded price changes with "R$ A → R$ B, −N% em K mudanças"; a dashed line of text when the price never changed.
- **Investigation seal and ring:** each checklist item shows its subject icon while pending and the state glyph once checked; progress is a conic ring with one segment per item in its state colour.
- **Simulation:** "Para onde vão os R$ X da venda" stacked bar (lance, taxas, custos, corretagem, lucro in verde) and a bid ruler mínimo → seu lance → máximo, the green zone being the bids that still meet the goal.
- **Collection trend:** per source, up to 14 recent runs as columns, novos up in indigo, saídos down in bronze, an error as a red dot.
- **Motion:** bars grow and the price line draws once when the view opens (600 to 900ms, ease-chegada); recalculations and polling redraw without replaying it.

### Proof block (signature component)
The heart of the "fato com prova" promise. Each condition or finding is shown as a label, a verdict chip (Permitido, Não permitido, Não informado, Fontes divergem), the original excerpt in italic quotation marks, the source name in muted ink, and a link that opens the source or the PDF at the cited page. A divergent, less specific source is shown underneath, never hidden.

## Do's and Don'ts

### Do:
- **Do** put the proof (excerpt, page, source, date) next to every fact, and mark everything else as hypothesis or "não informado".
- **Do** set every figure in tabular JetBrains Mono.
- **Do** keep one indigo-filled action per screen.
- **Do** use the soft Sopro shadow and 120–200ms ease-out transitions for new interactions, and respect `prefers-reduced-motion`.
- **Do** keep warm paper (papel-registro) as the page and folha-limpa as the sheet.

### Don't:
- **Don't** use green, amber or red for decoration. They are verdicts.
- **Don't** use bronze on buttons or actions. It is the brand's seal.
- **Don't** use heavy shadows (opacity above .14) on resting or near-resting elements.
- **Don't** render the literal text "null", empty boxes or placeholder "cartões fantasma". When there is no data, say what is missing.
- **Don't** add a dark theme without a decision. The system is light-only today (`color-scheme: light`).

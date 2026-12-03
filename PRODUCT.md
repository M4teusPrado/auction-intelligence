# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary user: an **assessoria de arrematação**, a professional who analyzes auction and bank-sale properties and gives clients an opinion on whether and how much to bid (e.g. Ruan, SG Arrematy). Each day they screen hundreds of new listings in São Paulo, set a few aside, investigate documents (edital, matrícula), simulate the return, and decide. They work at a desk, usually on a laptop, with PDFs open alongside the tool.

Secondary: Mateus, who builds and runs the tool. Whether investors who buy directly will become users is still open (see Capabilities and Constraints).

## Product Purpose

Auction Intelligence gathers properties from several Brazilian auction and bank-sale sources and guides the user through four steps for each one: **encontrar → investigar → simular → decidir**. The tool turns a raw listing into a defensible opinion. Success means the assessoria finds the opportunities worth a client's money sooner, and backs each recommendation with evidence rather than impressions.

## Positioning

Three things together, none of which a portal or listing aggregator can truthfully claim:

1. **Fato com prova.** Every piece of information carries its source, the original excerpt and a date. The AI only suggests: it never makes a legal or financial decision, and each of its suggestions is tied to a checked excerpt.
2. **Todos os portais, sem repetidos.** Caixa, auctioneers and banks in one place. The same property appears once, matched by matrícula and cartório, with the other listings named.
3. **Viável, não só barato.** Price is cross-checked against how the property can actually be bought (financing, FGTS, installments, cash only), occupancy, debts and a simulated return.

## Operating Context

- Sources today: Caixa (CSV list per state, plus the property page read on demand), Mega Leilões, Soleon auctioneer sites and Portal Zuk (SP). Collection runs automatically once a day per source and region. No source is read in bulk beyond what was agreed, and blocks or robots.txt are never circumvented.
- Documents: editais and matrículas in PDF, often scanned. They are read in a built-in viewer (pdf.js) that highlights the cited excerpt.
- Brazilian real-estate auction terms the UI uses as-is: edital, matrícula, cartório/CRI, praça, lance mínimo, comitente, leiloeiro, arrematação, Leilão SFI, venda direta, desocupação, ITBI, IPTU.
- The tool runs locally (Python stdlib server, SQLite) at 127.0.0.1. There is no public deployment.

## Capabilities and Constraints

- Funnel stages: Fila → Para analisar / Depois / Descartados, with decisions recorded as history. Nothing is ever deleted.
- AI (Claude) only runs when the user clicks. It is used for the preliminary opinion, transcription of scanned PDFs and reading the rules of collective editais. Cost per property matters to the user.
- Payment conditions, duplicate detection and calculations are fixed rules, not AI.
- New dependencies, frameworks or services need Mateus' approval. The base and its history must never be deleted.
- Personal data (CPF, RG, JUCESP) is masked and kept out of the repository.
- Open decision: whether the product stays internal or becomes a service sold to other assessorias or investors.

## Brand Commitments

- Name: **Auction Intelligence**.
- Language: Brazilian Portuguese, plain and direct. Fact, hypothesis and decision are always kept visibly apart, and the UI never presents a guess as a fact.
- "Avaliação da Caixa não é valor de mercado" and similar caveats are part of the product's honesty and stay.

## Evidence on Hand

- Real collected data in `captacao.db`: about 5,700 active listings, mostly in SP.
- Saved real pages used as test samples: `tests/amostras/`, `tests/exemplo_caixa*.{csv,html}`.
- Ruan's spreadsheet calculator (ROI, IRR, vacancy, SAC/PRICE financing) is the reference for the Simular step.
- No testimonials, clients, pricing or performance claims exist, and none may be invented.

## Product Principles

1. Prove it or label it: anything shown without a source is marked as hypothesis or as not informed.
2. Viability before price: a cheap property the client cannot pay for is not an opportunity.
3. One property, one card: show coverage across portals without repeating work.
4. The human decides: the tool prepares, cites and calculates, and the assessoria signs off.
5. Respect the sources: rate limits, robots.txt and terms are respected, and blocks are never circumvented.

# Point Penta Real Estate — PRD

## Problem Statement (verbatim)
Build a premium Dubai real estate brokerage website for Point Penta Real Estate LLC.
This is not an open property marketplace like Bayut or Property Finder. It is a real estate company website similar to haus & haus, Springfield Properties, and White & Co.
The website should help buyers, investors, landlords, and tenants discover UAE properties, enquire with Point Penta agents, use investment calculators, read area guides, and submit leads.
Only Point Penta admins and agents can add, edit, approve, publish, or remove listings. Public users can browse without login.
Before coding, first create the full architecture, sitemap, database schema, user roles, page structure, admin dashboard plan, CRM workflow, SEO strategy, AEO/GEO strategy, and development phases.

## User Personas
1. **Public buyer / tenant** — Browses listings, filters by community/price, submits enquiry, uses calculators.
2. **Investor** — Uses ROI/Golden Visa calculators, reads area guides + journal, submits investment enquiry.
3. **Landlord / vendor** — Fills valuation / list-with-us form.
4. **Agent** (staff) — Adds & manages own listings, tracks own leads, updates CRM stages.
5. **Admin** — Full CRUD on listings, approves agent submissions, publishes area guides, manages agents.

## Core Requirements (static)
- Public marketing site (dark, editorial, luxury theme).
- Property search, listing detail, area guides, journal, agents/team, services, about, contact, valuation, list-with-us.
- Investment calculators: mortgage, DLD fees, ROI/rental yield, Golden Visa eligibility, payment plan.
- AI concierge (Claude Sonnet 4.5 streaming) for property questions.
- AI listing-description generator inside admin dashboard.
- JWT email/password auth for admin & agents (public browsing needs no login).
- Admin dashboard (light theme) — listings CRUD, approvals, leads Kanban CRM, area guides CMS, agents management.
- Object storage for property images.
- SEO-friendly slugs (`/areas/downtown-dubai`), meta tags, structured data.

## Delivered (Phase 1 — Feb 2026)
- Full architecture doc `/app/architecture.md`.
- Backend: FastAPI + MongoDB with routes for auth, listings, leads, areas, journal, agents, uploads, calculators, AI streaming chat & AI describe-listing.
- Seed data: 1 admin, 1 agent, 8 listings, 6 area guides, 3 journal posts.
- Frontend routes: home, listings, listing detail, areas (index + detail), services, about, agents (index + detail), journal (index + detail), calculators, contact/valuation/list-with-us, login, admin (dashboard, listings CRUD + Kanban leads + areas + agents).
- AI Concierge floating chat with SSE streaming.
- Investment calculators (mortgage/DLD/ROI/Golden Visa).
- Object storage upload endpoint for property images (used by admin).

## Delivered (Phase 16 — Feb 2026): Home action bar, journal markdown rendering + images
- **Home hero KPI ribbon replaced with an Action Bar** — the 3 vanity numbers (communities / advisors / featured mandates) are gone. In their place: 3 actionable tiles that hover to dark-green with gold accents:
  1. **Book a property valuation** — RERA-licensed advisors · 24-hour turnaround → `/valuation`
  2. **Latest insight** — dynamically pulls the newest published journal title → `/journal/<slug>`
  3. **Speak to a partner** — Mon–Sat 9–19 GST direct WhatsApp `+971 55 739 6664`
  Also removed the unused `StatTile`/`useCountUp` render path (kept the hook for future use).
- **Journal detail: proper markdown rendering** — replaced the raw `<p>{j.body}</p>` block with `<ReactMarkdown remarkPlugins={[remarkGfm]}>` + a full prose theme (Georgia serif H2 at text-3xl / text-4xl, gold-accent H3, list markers, blockquote pull-quote, styled links, hr). Raw `#`/`##` hashtags no longer show anywhere.
- **AI heading repair** — added `_repair_markdown_headings()` post-processor in `journal_ai.py` that detects heading-shape lines (short, no terminal punctuation, followed by a paragraph) and re-injects the `## ` prefix that Claude occasionally omits. Wired into `generate_and_save_daily_post` and back-filled the existing Palm Jumeirah post (added 9 H2 markers).
- **Editorial photos interspersed** — `SECTION_IMAGES` pool of 5 stock Dubai/UAE photos rendered after the 1st and 3rd H2 blocks with `<figure>` + caption ("Editorial imagery · Dubai skyline").
- **Article page polish** — hero shows read-time estimate, publish date, category overline; end-of-article "About the desk" CTA with lead capture form; related-articles strip pulling latest 3 other journal posts.
- Added `react-markdown` + `remark-gfm` to frontend deps.


## Delivered (Phase 15 — Feb 2026): Buy filters, 2026 projects, community content, dev linking, dashboard clarity
- **Buy/Rent advanced filters** — Properties.jsx now fetches all 64 communities dynamically for the community dropdown. Advanced-filter panel adds Emirate, Developer, Bathrooms, Furnishing, View, Min sqft, Max sqft + Clear all. Backend `/api/listings` accepts new params: `emirate`, `developer_id`, `bathrooms_min`, `area_min`, `area_max`, `furnishing`, `view`.
- **Flagship projects roster** — new `uae_projects.py` seeds 10 curated 2026+ handovers and famous off-plan mandates (The Oasis by Emaar, Emaar Beachfront Address, Damac Lagoons Morocco, Sobha Hartland II, Palm Jebel Ali Frond Villas, Bluewaters Bay Tower 2, Palace Creek Harbour, Damac SAFA Two, Sobha Siniya Island, Aldar Saadiyat Grove). One-off migration purges the older DEMO_PROJECTS synthetic rows. Each row includes hero image, description, unit_mix, handover date, payment_plan, amenities.
- **Community content backfill** — startup migration auto-generates intro / description / lifestyle / connectivity paragraphs for all 64 communities that lacked them. Content is contextual to each community's name + emirate. Community detail pages (`/areas/<slug>`) no longer look empty.
- **Emirate filter tabs on Communities page** — `/areas` now shows chips for All / Dubai / Abu Dhabi / Sharjah / Ajman / RAK / Fujairah / UAQ with live counts, plus a search box, richer card layout with yield + investment score badges.
- **Developer detail** — already returns linked `projects` + `listings`. New flagship projects now surface under each developer's page automatically (Emaar shows The Oasis + Emaar Beachfront + Palace Creek Harbour, etc.).
- **Office hours** — added "Monday – Saturday · 9:00 a.m. – 7:00 p.m. GST" to Contact page, Footer, JSON-LD `openingHours`.
- **Admin dashboard "Featured on Home" panel** — new 3-column widget that shows exactly which residences / projects / communities are currently featured on the homepage, with quick-jump edit links + "Manage all →" CTAs so the admin can see and control home-page content at a glance.
- **Map aerial swap** — dark map hero backdrop changed from generic desert road to a Dubai skyline aerial.


## Delivered (Phase 14 — Feb 2026): Editorial hero, featured projects, admin controls, i18n unlock, map redesign
- **Hero pinned to the opening viewport** — Home hero section now uses `min-height: calc(100svh - 72px)` with tightened top padding so the hero title, search bar, image and KPI ribbon all fit within the first screen. Removed the excess bottom padding.
- **Interactive KPI ribbon** — new `StatTile` component with `useCountUp` hook (IntersectionObserver + cubic-ease). Numbers animate from 0 to target when scrolled into view; tiles hover-lift + swap to dark-green with gold-accent trend arrow. 3 KPIs: Communities, Advisors, Featured mandates.
- **Featured Projects section** — new "Off-plan spotlight" section between Featured Residences and Communities. Pulls `/api/projects?featured=true`, renders 3 tall poster-style cards with gold "FEATURED" pill + status pill, developer name, community, from-price. Hidden when nothing is featured.
- **Admin-controlled featured surfaces** — all three home surfaces (listings, projects, communities) now respect a `featured` flag. `CommunityIn` gained `featured: bool`, `/api/communities` accepts `featured` query + `limit`. `CommunityForm.jsx` gets a "Featured on Home" checkbox. Listings + Projects already had it. Seeded 3 featured projects + 5 featured communities for immediate display.
- **Admin sidebar de-cluttered** — removed the duplicate "POINT PENTA · Control room" text logo. The client-shared image logo is now centered and larger (h-14) as the sole brand mark.
- **Rentals delete** — `Rentals.jsx` admin table now has a red DELETE action next to Edit + Publish. Calls existing `DELETE /api/listings/{id}` with confirm dialog.
- **Translation unlocked** — `/api/i18n/status` now returns all 7 enabled languages by default. One-off startup migration promotes any `ar/ru/zh/fr/ja/ko` in `draft/not_started/missing` to `published`. Static UI strings for all 7 languages already ship in `i18nStrings.js`; DB content still falls back to English per-item if no translation exists.
- **Map page redesigned** — dark editorial theme (`bg-[#0B0E14]`) with photographic hero backdrop + gradient overlay, "Point Penta · Live map" overline, "Dubai on one map. Every mandate, live." headline, 4 glassmorphic stat cards (Projects / Live listings / Communities / Pins on screen), CartoDB dark basemap, vibrant new pin colours (gold / red / mint), gold-accented filter panel.


## Delivered (Phase 13 — Feb 2026): Agent CRUD, Daily AI journal, Auto-map, Responsive, Project bug fix
- **Map "project error" bug fixed** — `skyline-residences` (and any incomplete project) was rendering a broken hero image + empty description. `ProjectDetail.jsx` now uses a Dubai skyline fallback image, a graceful "Detailed developer briefing is being prepared..." fallback description, only-render-when-data section guards, mobile-friendly layout, and a proper 404 screen for missing slugs.
- **Admin agent editor** — new `/admin/agents` UI: table of all agents + admins, search, edit dialog (name, email, password/reset, phone, bio, languages, specialisations, role, active toggle) + headshot upload. Backend: `GET/PUT/DELETE /api/admin/agents/{id}`, `POST /api/admin/agents/{id}/photo`, `AgentUpdate` model with `exclude_unset=True` PATCH semantics, self-lockout + last-admin guards.
- **Daily AI journal generator** — new `/app/backend/journal_ai.py` with a 30-topic bank of Dubai real-estate editorials. APScheduler runs `_daily_journal_job` at **07:00 GST** using Claude Sonnet 4.5 via Emergent LLM key. Each post: 1,300–1,600 words, H2/H3 structure, FAQ section, natural language for AEO/GEO. Drafts land in `/admin/journal` for review + one-click publish. Manual `POST /admin/journal/generate` for on-demand drafts. **First verified draft ("Palm Jumeirah at 25") = 1,751 words.**
- **Auto-map for new projects** — `_auto_fill_project_coords()` helper looks up the community centroid from `area_guides` and copies lat/lng (with deterministic slug-based jitter) into `POST /admin/projects` + `PUT /admin/projects/{slug}` so every new project appears on `/map` without manual coordinate entry.
- **Mobile + iPad responsiveness** — global `overflow-x: hidden; max-width: 100vw` guard on `html, body`. Home hero: `text-4xl sm:text-6xl` cap, search bar min-w-0 + w-full, flex-wrap on quick-link chips. Verified iPhone 12 (390px) has zero horizontal overflow (scrollWidth = viewport).


## Delivered (Phase 12 — Feb 2026): Home + Services UX batch, contact rebrand
- **Hero gap reduced** — Home hero top padding cut from `pt-14 lg:pt-24` to `pt-4 lg:pt-8` so the hero image sits close to the header.
- **"12 years / trusted mandates" copy removed** — TestimonialsStrip heading changed to "What our clients actually say."
- **Manifesto redesigned** — dark canvas (`bg-[#101418]`), sticky left-column headline + intro copy, right-column 4-tile grid with gold-accent numerals (01/02/03/04) and hover lift. Tiles: No portals, No listings farm, Aligned incentives, Institutional rigour.
- **Communities section redesigned** — full-width bento grid (2 lg-col hero + 5 varied tiles), gradient bg, gold accent bar that grows on hover, "View area guide" reveal on hover, "Explore all communities" CTA in the section header.
- **PropertyCard Favorite + Compare buttons now always visible** — fixed `bg-white text-white` → `bg-white text-[#0F3D2E]` in both FavoriteButton and CompareCheckbox, added shadow-sm so they float above the image. No longer hover-dependent.
- **Services page aligned with "Five ways we work"** — rewrote `/services` to use the same 5 tiles as the Home strip (Sales & Advisory, Leasing, Off-plan, Investment desk, Property management), each with expanded copy, numbered corner, hover lift and per-tile deep-link CTA.
- **Contact rebrand** — phone `+971 55 739 6664`, email `info@pointpenta.com` everywhere: Footer, Contact page, JSON-LD schema, WhatsApp deep-link (`wa.me/971557396664`), Properties rentals WhatsApp CTA, Sarah's phone in seed, Resend `RESEND_REPLY_TO`, and the branded HTML email letterhead footer.


## Delivered (Phase 11 — Feb 2026): Real email dispatch via Resend + domain migration
- **Resend transactional email wired** — `POST /api/admin/leads/{id}/send-email` now dispatches real HTML emails via Resend using `asyncio.to_thread` (non-blocking). New env vars: `RESEND_API_KEY`, `RESEND_FROM_EMAIL` (default `Point Penta <noreply@pointpenta.com>`), `RESEND_REPLY_TO` (default `hello@pointpenta.com`).
- **Branded HTML letterhead** — plain-text template bodies are converted to a Point Penta branded HTML wrapper (table-based, inline CSS, Georgia serif, Ithra Tower footer) so agent emails look professional in every client. Both `text` and `html` are sent.
- **Provider errors surface in CRM timeline** — failed dispatches (e.g. unverified domain) are logged as activities with `outcome=failed: <reason>`, so agents see the failure in the lead timeline. Frontend toast shows the specific error.
- **Domain migration `.ae → .com`** — all Point Penta emails are now on `pointpenta.com`. Updated: seed users (admin + 6 agents), env vars, footer, contact page, JSON-LD schema, all 7 test files, `test_credentials.md`. Added idempotent startup migration that consolidates any legacy `@pointpenta.ae` DB rows into `@pointpenta.com` (deletes duplicates when both exist, renames otherwise).
- **DNS not yet verified** — Resend domain `pointpenta.com` is registered but awaiting SPF/DKIM records at DNS. Records provided to user for GoDaddy/Cloudflare setup.


## Delivered (Phase 10 — Feb 2026): Iteration-9 P0 data & schema fixes
- **Legacy DEMO_DEVELOPERS purge migration** — 8 null-emirate legacy rows (`emaar`, `damac`, `sobha`, `aldar`, `meydan`, `nakheel`, `meraas`, `select-group`) are now deleted on startup so `UAE_DEVELOPERS` (82 factual UAE rows) can populate cleanly. Removed the redundant `DEMO_DEVELOPERS` seeding loop from `server.py`.
- **Developer self-heal on startup** — every developer row missing core fields (emirate, headquarters, description, logo, website, year_established) is backfilled from `uae_developers.py`. Protects against accidental full-replace PUTs that wipe fields.
- **Welcome email template migration** — one-off update-in-place forces the `Welcome — new enquiry` body to include the new office address (`902, Ithra Tower, Al Garhoud, Dubai, UAE`). The idempotent seeder previously left the DB row stale.
- **`PUT /api/admin/developers/{slug}` hardened** — new `DeveloperUpdate` model with all-optional fields + `model_dump(exclude_unset=True)`. Partial payloads now behave as PATCH; missing keys are no longer wiped.
- **Test result**: `pytest backend/tests/test_v8_admin_developers.py` → 17/17 pass.


## Delivered (Phase 7 — Feb 2026): i18n gating, admin-only rentals, full UAE communities database

- **i18n publish gating** — the incomplete-translations bug is fixed:
  - New collection `i18n_settings` tracks a global publish status per language (`not_started` | `draft` | `review` | `published`).
  - Each entity translation carries `translations.{lang}._status` = `draft` | `review` | `published`.
  - **A translation reaches the public site only when BOTH the global lang AND the entity-level `_status` are `published`.** Otherwise → English fallback (no mixed-language pages, no partial content).
  - `LanguageSwitcher` calls `GET /api/i18n/status` and hides itself when only English is enabled.
  - Machine-translated content (Emergent LLM bulk endpoint) is saved as `_status='draft'` — never public.
  - One-off migration on startup marks all pre-existing machine translations as `draft` so nothing that was already public keeps leaking.
  - Admin dashboard at `/admin/translations` — matrix UI for setting per-language site status + coverage grid + per-entity bulk draft trigger.
  - **Cache fix (P0)**: read endpoints call `await _allowed_langs()` per request so admin publish/unpublish reflects immediately.
- **Rental inventory is admin-only** — new visibility gate:
  - New field `listings.visibility` = `admin_only` (default for `listing_type=rent`) | `public`.
  - `/api/listings?listing_type=rent` returns zero public rentals; `GET /api/listings/{id}` returns 404 for admin-only rentals.
  - New admin route `/admin/rentals` — table + filter chips + publish-to-public toggle.
  - Public `/rent` shows a "private inventory" notice + "Talk to an advisor" CTA — no rental cards leak.
  - Backfill migration flips all existing rentals to `admin_only` on startup.
- **UAE communities expanded to 64** — Dubai (47) + Abu Dhabi (8) + Sharjah (4) + Ras Al Khaimah (3) + Ajman (1) + Fujairah (1). Each seeded with lat/lng + hero image + tagline. Full list in `/app/backend/uae_communities.py`.
- **Community model + detail page enriched** — added fields: `beaches[], parks[], capital_appreciation, investment_analysis, related_blog_slugs[], related_agent_ids[]`. `/api/communities/{slug}` now returns `off_plan_projects`, `ready_projects`, `developers`, `agents`, `related_blogs`. Community detail page renders all sections (schools, hospitals, metro, malls, beaches, parks, investment analysis, off-plan projects, ready projects, developers active, related blogs).
- **Interactive map updates automatically** — `/api/map/pins` reads the live projects/listings/communities collections so every admin add/edit/delete propagates instantly.
- **Alnair** — placeholder untouched (returns 501 until credentials arrive).

**Tests**: iteration_6 caught + iteration_7 confirmed the cache bug fix. 142/144 backend pytest pass (2 unrelated pre-existing data assertions).


- **Lead activity timeline** (`/admin/leads/{id}`): full CRM log with 4 activity types (note, call, viewing, task) each with title, body, outcome and optional scheduled_at. Activities are stored in `lead_activities` collection; every add updates the parent lead's `latest_activity_at`. Delete supported.
- **Email templates** (`/admin/email-templates`): full CRUD, with 5 seeded starters (Welcome, Followup, Viewing, Pricing, Closing). Category-tagged. Body supports `{{name}}`, `{{email}}`, `{{phone}}`, `{{listing_title}}`, `{{agent_name}}` interpolation.
- **Send-email flow**: from any lead detail page, agents can pick a template (or write from scratch), review the auto-filled subject/body, and click "Send & log". Server-side POST `/api/admin/leads/{id}/send-email` interpolates variables from the lead + user context, records an `email` activity in the timeline, and returns a delivery status. **MOCKED**: actual email dispatch is stubbed — the endpoint records the activity and returns `delivery: "queued (no provider configured — activity logged)"`. When `RESEND_API_KEY` or `SENDGRID_API_KEY` env is set the branch flips to real dispatch (integration to be wired next).
- **Full multilingual — English + Arabic + Russian + Chinese + French + Japanese + Korean**:
  - Hand-translated UI chrome in `/app/frontend/src/lib/i18nStrings.js` (nav, home hero, CTAs, footer, common labels, form labels — ~70 keys × 7 languages).
  - `LangProvider` + `useLang` hook + `LanguageSwitcher` (Globe dropdown in Nav, and in mobile menu). Persists in `localStorage["pp.lang"]`.
  - **Arabic RTL layout** — `document.documentElement.dir="rtl"` on switch, `body.pp-rtl` CSS class, mirrored icons via `data-flip-in-rtl`.
  - **Content translations** via LLM: `POST /api/admin/translate` translates a single doc into a target language; `POST /api/admin/translate/bulk?entity=community&langs=ar,ru,zh,fr,ja,ko` bulk-translates up to `limit` docs. Translations cached in a `translations: {lang: {field: text}}` sub-doc on each entity.
  - **Auto-serving**: axios interceptor appends `?lang=xx` to every GET when the user is non-EN; backend read endpoints (`/listings`, `/areas`, `/projects`, `/communities`, `/journal`) overlay the cached translation onto the response.
  - **Admin trigger**: "Translate all" buttons on `/admin/projects` and `/admin/communities` fire the bulk endpoint (uses Claude Sonnet via Emergent LLM key).
- **Alnair**: skipped this round per user request — placeholder endpoint still returns 501 until `ALNAIR_API_URL` / `ALNAIR_API_TOKEN` env vars are set.
- **Tests**: 128/128 backend pytest pass; full Playwright frontend suite pass. See `/app/test_reports/iteration_5.json`.


- **Rich Communities database**: extended area_guides with emirate, city, sub_community, description, lifestyle, connectivity, schools[], hospitals[], metro_access[], bus_access[], malls[], landmarks[], amenities[], scores (investment/family/luxury), latitude, longitude, SEO title/description, FAQs, publish_status (draft/review/published). Existing 12 communities backfilled with lat/lng + scores on startup.
- **Rich Projects database**: extended projects with sub_community, city, emirate, unit_types[], amenities[], nearby_landmarks[], latitude, longitude, brochure_url, floor_plans[], SEO fields, FAQs, publish_status, import_source. Existing 12 projects backfilled with jittered coords.
- **Interactive Dubai map** `/map`: Leaflet + OSM CARTO light tiles. Filters (community, developer, status, price min/max, property type, bedrooms min) and layer toggles (Projects / Live listings / Communities). Custom P/L pin icons + community halos. Popups with mini card + link to detail. Auto-fits bounds to visible pins.
- **Data import system** (`/admin/imports`): CSV upload, Excel (.xlsx) upload, JSON payload, XML feed with configurable record_tag, Google Sheets sync via "Publish to web" CSV URL, approved external API (URL + auth header + json_path), Alnair placeholder (returns 501 until ALNAIR_API_URL/ALNAIR_API_TOKEN env vars are set). All imports land as **draft** and never as public.
- **Approval workflow** (`/admin/approvals`): admin-only page listing all draft/review projects & communities with Publish / Mark for review / Send back to draft actions. Uses `/api/admin/approve/{type}/{id}?action=publish|reject|review`.
- **Admin CRUD**: full Projects & Communities admin (list + new + edit + delete) with all rich fields including FAQs, gallery, floor plans, SEO fields.
- **New endpoints**: `/api/communities`, `/api/communities/{slug}`, `/api/admin/communities` (POST/PUT/DELETE), `/api/admin/projects` (POST/PUT/DELETE/GET), `/api/admin/import/csv|excel|json|xml|gsheet|api|alnair`, `/api/admin/drafts`, `/api/admin/approve/{doc_type}/{doc_id}`, `/api/map/pins`.
- **Nav**: `Map` link added between Projects and Communities on public nav.
- **Theme legibility fixes**: fixed all remaining `text-white` on white/beige-background bugs in Calculators result cards, MortgagePrequal result, AreaDetail FAQ + Stat, PropertyDetail FAQ + Meta, TestimonialsStrip author, AgentDetail Info, Faq page, Projects card price, Compare titles. Fixed AdminLayout active nav class (was invisible `bg-white text-white` → now `bg-[#0F3D2E] text-white`). Fixed three admin action buttons (Leads, Agents, Listings filter pill, ImageUploader) that had invisible `bg-white text-white`.
- **Legal / ethical**: No scraping. Imports are for approved sources only. Alnair endpoint is a config-gated placeholder.


- **Editorial white theme (haus & haus style)**: swapped the entire palette from dark to warm white/limestone with deep emerald #0F3D2E as the sole accent. Ink #101418 typography, #E8E3D8 lines, #F7F4EE surface, #101418 footer to anchor the body.
- **New home hero** — haus & haus-inspired: white background, oversize serif headline with italic subline, inline 3:4 photo card with a floating on-file stat card, editorial KPI ribbon below.
- **Component palette flip**: Nav (white + subtle bottom border, emerald accents), Footer (ink), PropertyCard, LeadForm, AIChat panel, Login page, admin retains its own light theme.
- **Hero pages** (AreaDetail / JournalDetail / DeveloperDetail / ProjectDetail) keep full-bleed dark image + gradient with explicit  for legibility.
- **CTA hover**: emerald buttons now transition to black-on-white instead of gold-on-white.
- **Logo**: Point Penta wordmark + diamond icon (UAE · India) now integrated in Nav, Footer and Admin sidebar. Sourced from client asset.
- **Type system**: Manrope Bold 700 (h2-h6) / 800 (h1) for headings, Manrope Medium 500 for body. `.font-serif` class re-mapped to Manrope Bold so all existing markup respects the brand system without a rewrite.

## Delivered (Phase 3 — Feb 2026): `developers` (8), `projects` (12), `testimonials` (6), `faqs` (10). Listings now carry `developer_id` + `project_id` foreign keys and are auto-enriched with `developer_slug`, `developer_name`, `project_slug`, `project_name` on detail read.
- **20 realistic UAE mandates** across Downtown Dubai, Palm Jumeirah, Dubai Marina, Business Bay, MBR City, DIFC, Bluewaters Island, Dubai Creek Harbour, Damac Hills, JVC, Yas Island and Arabian Ranches — from AED 750K studios to AED 42.5M Palm Jumeirah villas.
- **6 agents** rotated across all listings so every team profile has inventory.
- **New endpoints**: `/api/developers`, `/api/developers/{slug}`, `/api/projects`, `/api/projects/{slug}`, `/api/testimonials`, `/api/faqs`.
- **New public pages**: `/developers`, `/developers/{slug}`, `/projects`, `/projects/{slug}`, `/faq`.
- **Home**: TestimonialsStrip section with 4 client testimonials.
- **PropertyDetail**: cross-links to `/developers/{slug}` and `/projects/{slug}`.
- **Backend indexes**: on slugs and foreign keys (`developer_id`, `project_id`) for scalability.

## Delivered (Phase 2 — Feb 2026)
- **SEO**: `<SEO>` Helmet wrapper with title/desc/canonical/OG/Twitter/JSON-LD per page. Schemas: RealEstateAgent org, RealEstateListing, BreadcrumbList, FAQPage. `/api/sitemap.xml` + `/api/robots.txt` (dynamic).
- **Maps**: Interactive Leaflet + OSM CARTO dark tiles. `PropertyMap` on every listing (uses lat/lng fallback to community centroid). `CommunityMap` with colour-coded POI markers (schools, hospitals, metro, malls, landmarks) driven by `/app/frontend/src/data/areaPois.js`.
- **Property management**: Multi-image upload with **drag-and-drop reordering** (`ImageUploader`), cover-badge on first image; new listing fields — `video_url`, `tour_url` (360°), `brochure_url`, `floor_plan_url`, `latitude`/`longitude`, `faqs[{q,a}]`.
- **Search**: advanced filters + sort (Newest/Price/Beds/Area), Save Search (localStorage, chips at top of Properties), Favourites, Compare up to 4 (floating `CompareBar` + side-by-side `/compare` table), Recently viewed strip.
- **Communication**: WhatsApp deep-link (wa.me) on every property, community, and agent — pre-filled context. Lead creation now writes a `notifications` row; admin can view via `GET /api/admin/notifications` and mark read.
- **Dashboard**: `/admin/analytics` — 4 KPI cards, 14-day leads sparkline, 6-stage pipeline bars, top-viewed mandates, community distribution. Listing detail auto-increments `views`.
- **Mortgage & Investment**: added AED-vs-INR currency appreciation calculator (`/api/calc/currency`) and mortgage pre-qualification (`/api/calc/pre-qualification` — creates lead + notification). Dedicated page `/mortgage-pre-qualification`.
- **i18n**: `strings.js` with locale/direction and namespaced string set; ready to mirror as `strings.ar.js` etc.
- **Performance**: react-helmet-async, `loading="lazy"` on all card/gallery images, `preconnect` on fonts + images host, single canonical per page, org JSON-LD hoisted to layout so it appears on every page without duplication.
- **DRY refactor**: shared `LeadForm`, `WhatsAppButton`, `Breadcrumbs`, `FavoriteButton`, `CompareCheckbox`, `SEO`, `PropertyMap`/`CommunityMap`, `ImageUploader` — no more inline duplicates.

## Delivered (Phase 18 — Feb 2026): Bulk i18n automation
- **`POST /api/admin/translate/run-all`** — fire-and-forget background job that iterates every listing / project / community / journal × every target language and machine-translates any missing (doc, lang) pair via Emergent LLM (Claude Sonnet 4.5). Progress persisted in `db.translation_jobs`.
- **`GET /api/admin/translate/job/{id}`** + **`GET /api/admin/translate/latest-job`** — poll live progress (done / total / errors / percent). `latest-job` lets any admin session hydrate the current run without needing the job id.
- **`POST /api/admin/i18n/publish-all-drafts`** — one-shot: promotes every draft/review translation → published across all entities and all 6 target languages, AND flips global lang statuses to published.
- **Admin UI `/admin/translations`** — new "One-click automation" card with two buttons (`Run full bulk translate`, `Publish all drafts`), a live progress bar auto-hydrating on mount, and status text ("Running in the background — safe to leave this page").
- Seeded run verified: 798 pairs (34 listings + 28 projects + 64 communities + 7 journals × 6 langs) queued and processing at ~0.4 pairs/sec with 0 errors.

## Delivered (Phase 19 — Feb 2026): Security hardening + code review fixes
- **Test credentials → env-overridable** — all six `/app/backend/tests/*` files now source credentials via `os.environ.get("TEST_ADMIN_EMAIL", …)` / `TEST_ADMIN_PASSWORD` / `TEST_AGENT_EMAIL` / `TEST_AGENT_PASSWORD` with the demo defaults documented in `/app/memory/test_credentials.md`. CI can inject different values without touching the codebase.
- **SHA-256 replaces MD5** — `server.py:_normalise_project_row` used MD5 to derive a deterministic map-pin jitter salt. Swapped to SHA-256 (still deterministic; not security-relevant but silences Bandit-class scanners).
- **Crash-recovery for translation jobs** — added startup handler that marks any `status='running' | 'queued'` job as `failed` with an explanatory message. Prevents the admin UI from showing a phantom "in progress" job after a hot-reload / restart.

## Deferred (backlog — real but large-scope)
- **Complexity refactors** flagged by code review:
  - `seed_demo_content()` (~285 lines, complexity 52) — split into `_seed_users` / `_seed_listings` / `_seed_communities` / `_seed_journal` etc.
  - `list_listings()` — extract a `ListingsFilter` model / dataclass; move filter branches into functions.
  - `map_pins()` — extract pin builders per-entity.
  - `forgot_password()`, `admin_send_email()`, `admin_translate_bulk()`, `seed_admin()`, `_normalise_row()`, `journal_ai.generate_and_save_daily_post()` — split responsibilities.
  - **Blocker**: safe refactoring requires broader test coverage. Suggest: add pytest coverage over these critical paths first, then refactor incrementally with each PR guarded by regression tests.
- **Not action items (false positives from static analyzer):**
  - The report flagged `is None` / `is not None` as "incorrect literal comparison". That's the correct PEP-8 idiom for singleton checks — no change needed.
  - "3 undefined variables" — ruff on `/app/backend` reports zero. No line numbers were provided; likely a stale scan.

## Delivered (Phase 20 — Feb 2026): Bulk translation job completed
- Ran the full-site machine translation to completion: **798/798 pairs processed, 3 errors (0.4% failure rate).**
- Coverage promoted to `published` via `POST /api/admin/i18n/publish-all-drafts`:
  - 204 listings · 168 projects · 381 communities · 42 journals = **795 translation blocks live**
  - All 6 target languages (AR/RU/ZH/FR/JA/KO) flipped to globally published.
- Verified public API returns translated content for `?lang=ar/zh/ru/…` with proper-noun preservation (Point Penta, Emaar, Burj Khalifa left untranslated).
- 3 failed pairs fall back to English gracefully (`_apply_translation` design) — safe to re-run bulk translate later to fill gaps.

## Delivered (Phase 21 — Feb 2026): hreflang SEO + query-param deep-link i18n
- **`SEO` component upgraded** — every page now emits `<link rel="alternate" hreflang>` tags for all 7 supported languages plus `x-default`. BCP-47 mapping: `ar` also emits `ar-AE` for UAE regional targeting; Chinese emits `zh-CN`. Canonical stays clean (no `?lang=` param on English canonical URL).
- **`LangProvider` reads `?lang=xx` URL query on mount** — Google-crawled deep-links (e.g. `https://pointpenta.com/properties?lang=ar`) now correctly render in Arabic with `<html lang="ar" dir="rtl">` applied and the choice persisted to localStorage.
- **Bug fix: `LanguageSwitcher` no longer wipes valid `?lang=` deep-links** — the "reset to English if not in enabled list" guard used to fire before `/i18n/status` returned, silently reverting `?lang=ar` back to English. Now gated on an `enabledLoaded` flag.
- **Verified live**: 9 hreflang link tags render on every page; `?lang=ru` on `/properties` renders Russian nav ("Купить, Аренда, Проекты…") and Russian listing titles ("Вилла с 5 спальнями"); `?lang=ar` on `/` renders full RTL Arabic hero.
- **SEO impact**: Google can now serve the correct language variant to search users worldwide — critical for Arabic (UAE), Russian (CIS), Chinese (mainland) organic traffic capture.

## Backlog
- **P1**: Advanced map view (Google Maps / Mapbox). Multi-image gallery upload UX with drag-drop. Saved searches. Compare-properties view. WhatsApp lead notifications.
- ~~**P1**: Security-event email notification to `immuzammil8@gmail.com` when an admin password is changed.~~ ✅ **DONE (Feb 2026)** — see Delivered section.
- ~~**P1 (user action)**: Verify Resend DNS records for `pointpenta.com`.~~ ✅ **DONE (Feb 2026)** — domain fully verified (DKIM + SPF), live send confirmed.
- **P2**: Full multilingual — **Arabic, Russian, Chinese, French, Japanese, Korean** (i18n scaffolding via `strings.js` already in place). Mortgage pre-qualification form → bank API. Referral programme portal.
- **P2**: Agent-side lead activity timeline + email templates. Analytics dashboard (listings views, lead conversion).
- **P2**: Enable Alnair live import once official API creds arrive (config-only switch — endpoint & UI already in place).
- **P2**: Bulk publish AI translations (AR/RU/ZH/FR/JA/KO) from admin once seed content is machine-translated. Upload developer logos via new admin UI.
- **Refactor**: split `/app/backend/server.py` (~3000 lines) into `/models`, `/routes`, `/services`.

## Delivered (Phase 17 — Feb 2026): Admin CSV input UX fix
- **Bug fix (P0)** — Users could not type spaces or trailing commas in admin CSV inputs (Nearby landmarks, Amenities, Schools, Malls, etc.) because every keystroke ran `split(',').map(trim).filter(Boolean)`, stripping in-progress text and trailing tokens.
- Introduced reusable **`CsvInput` component** at `/app/frontend/src/pages/admin/CsvInput.jsx` that keeps a local raw text state; parses to array on change, canonicalises to `"a, b, c"` on blur, and syncs from parent value only when not focused.
- Wired into **ProjectForm** (unit types, amenities, landmarks, gallery, floor plans), **CommunityForm** (schools, hospitals, metro, malls, landmarks, amenities, gallery), **DeveloperForm** (emirates of operation, awards), **ListingForm** (amenities, features).
- Verified by testing agent: 19/19 assertions passed including multi-word entries, trailing spaces, `x, ` patterns, save-draft, and edit-existing regression.

## SEO / AEO / GEO Strategy (summary — full doc in /app/architecture.md)
- Human-readable URL slugs, JSON-LD structured data for listings & organisation, OpenGraph, per-page meta, area landing pages with 700-word editorial intros for topical authority, journal posts targeting long-tail investor queries, `#pointpenta` proper noun consistency for AEO/GEO answer surfaces.

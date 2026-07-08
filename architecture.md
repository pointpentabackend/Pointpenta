# Point Penta Real Estate LLC — Architecture Document

## 1. Product Positioning
Point Penta is a boutique Dubai brokerage. The website is a **company site** (not an open marketplace). Only staff can post listings; the public browses, enquires and uses tools. The tone is editorial and confident — closer to *haus & haus*, *Springfield Properties* and *White & Co* than to Bayut / Property Finder.

## 2. High-level Architecture
```
                +---------------------------+
                |   Public marketing site   |
                |   (React, dark theme)     |
                +-------------+-------------+
                              | REST + SSE
                +-------------v-------------+
                |     FastAPI backend       |
                |   /api routes only        |
                +---+----------+------------+
                    |          |          |
             +------v--+   +---v----+  +--v---------------+
             | MongoDB |   | Object |  | Claude Sonnet 4.5|
             | (Motor) |   |Storage |  | via Emergent LLM |
             +---------+   +--------+  +------------------+
```

- **Frontend**: React 19 + React Router 7 + Tailwind + Shadcn UI + Framer Motion + Phosphor icons + Lenis smooth-scroll.
- **Backend**: FastAPI + Motor (async MongoDB) + PyJWT + bcrypt + emergentintegrations (LLM + object storage).
- **Auth**: JWT (HttpOnly cookie + `Authorization: Bearer` fallback). Roles: `admin`, `agent`.
- **AI**: Claude Sonnet 4.5 (`claude-sonnet-4-5-20250929`) via Emergent LLM key. Public streaming chat + admin describe-listing.
- **Storage**: Emergent object storage under `pointpenta/uploads/{user_id}/{uuid}.{ext}`.

## 3. Sitemap
Public
- `/` — Home
- `/properties` — Listings search
- `/properties/:id` — Listing detail
- `/off-plan` — Off-plan projects (filtered listings)
- `/rent` — Rental listings (filtered)
- `/commercial` — Commercial (filtered)
- `/areas` — Area guides index
- `/areas/:slug` — Area guide detail
- `/services` — Services (buy, sell, rent, manage, invest)
- `/agents` — Team
- `/agents/:id` — Agent detail
- `/journal` — Insights index
- `/journal/:slug` — Journal detail
- `/calculators` — Investment calculators
- `/valuation` — Free valuation form
- `/list-with-us` — Vendor onboarding
- `/contact` — Contact page

Staff
- `/login`
- `/admin` — Dashboard
- `/admin/listings` — Manage listings
- `/admin/listings/new` — Create listing (with AI describe)
- `/admin/listings/:id/edit`
- `/admin/leads` — Kanban CRM
- `/admin/areas` — Area guides CMS
- `/admin/agents` — Manage agents (admin only)

## 4. Database Schema (MongoDB)
```jsonc
users {
  id, email, password_hash, name, role: "admin"|"agent",
  phone, photo_url, bio, languages[], specializations[], created_at
}
listings {
  id, reference, title, description, listing_type, property_type,
  price, price_period, currency, bedrooms, bathrooms, area_sqft,
  community, sub_community, city, address, latitude, longitude,
  amenities[], features[], furnished, view, developer, completion_date,
  payment_plan, images[], floor_plan_url, permit_number,
  agent_id, featured, status: "pending"|"published"|"archived",
  created_at, updated_at
}
leads {
  id, name, email, phone, message, source, interest, budget,
  listing_id, listing_title, assigned_agent_id,
  stage: "new"|"contacted"|"qualified"|"viewing"|"offer"|"closed"|"lost",
  notes, next_action_at, created_at, updated_at
}
area_guides {
  id, slug, name, tagline, hero_image, intro, lifestyle,
  connectivity, schools, amenities[], average_price_apartment,
  average_price_villa, average_rent_apartment, rental_yield,
  gallery[], published, created_at
}
journal {
  id, slug, title, excerpt, body, hero_image, category, author, published, created_at
}
files {
  id, storage_path, original_filename, content_type, size,
  uploaded_by, is_deleted, created_at
}
chat_history { session_id, role, content, created_at }
```

## 5. User Roles
| Role   | Capability |
|--------|-------------------------------------------------------------|
| Public | Browse, filter, enquire, calculators, AI concierge chat.    |
| Agent  | Create/edit own listings (submitted as `pending`), view own leads, update CRM stages on own leads, use AI-describe. |
| Admin  | All agent powers + approve/publish/archive/delete any listing, manage agents, edit area guides & journal, view all leads. |

## 6. Admin Dashboard Plan
- **Dashboard**: KPI cards (published listings, pending approvals, new leads this week, closed deals), quick actions.
- **Listings**: Table with status filters, inline actions (edit, publish, archive), "New listing" form with AI-generate description button.
- **Leads (CRM)**: Kanban board (columns: New → Contacted → Qualified → Viewing → Offer → Closed / Lost). Drag between columns updates stage. Detail drawer shows enquiry, listing context, agent notes.
- **Area guides**: List + edit form.
- **Agents**: Admin can add new agents (creates login).

## 7. CRM Workflow
1. Public submits enquiry (`POST /api/leads`). Auto-assigned to listing's agent.
2. Lead lands in `new` column of Kanban.
3. Agent updates `stage` via drag-drop (`PUT /admin/leads/:id`).
4. Notes / next-action-at are captured in a side drawer.
5. Closed / lost leads archive but remain queryable.

## 8. SEO Strategy
- Server-friendly slugs for areas & journal.
- `<title>` / `<meta description>` per page via `react-helmet-async` (deferred to P1).
- JSON-LD `RealEstateListing` schema on listing detail; `RealEstateAgent` schema on team page.
- Editorial 700+ word intros on area pages for topical authority.
- Internal linking: listings → community → area guide → related journal posts.
- Sitemap.xml + robots.txt (deferred to P2).

## 9. AEO / GEO Strategy
- Answer-Engine Optimisation: FAQ blocks on each area guide + service page written in Q&A format ("How much is a 2-bedroom in Downtown Dubai?"). This is what GPT / Gemini / Claude summarise from.
- Consistent brand entity — always "Point Penta Real Estate LLC" — helps LLM disambiguation.
- Structured `Organization` + `LocalBusiness` schema on `/contact` and homepage footer with lat/long, opening hours, service area.
- Own the "Dubai boutique brokerage" long-tail through journal posts using declarative titles.

## 10. Development Phases
- **Phase 1 (this drop)**: Architecture, backend (auth + listings + leads + areas + journal + calculators + AI + upload), demo seed, full public site, admin dashboard (listings CRUD + Kanban leads + areas + agents), AI concierge chat.
- **Phase 2**: Advanced filters, saved searches, compare, multi-image drag/drop uploader, WhatsApp notifications, Google Maps integration, meta/OG tags, JSON-LD, sitemap.
- **Phase 3**: Multilingual (AR/RU/ZH), analytics dashboard, referral programme, mortgage pre-qual, banking APIs.

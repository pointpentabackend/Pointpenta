"""Daily journal auto-generation for Point Penta.

- Picks the next un-used topic from JOURNAL_TOPICS.
- Calls Claude Sonnet 4.5 via Emergent LLM key with a strict editorial prompt.
- Inserts the generated post into db.journal as draft (admin publishes).
- Includes SEO fields (title, slug, meta_description, JSON-LD ready fields).
- Scheduled daily at 07:00 GST via APScheduler.

Topics span: Dubai off-plan launches, community deep-dives, Golden Visa,
DLD fees, ROI/yield studies, mortgage, tax, legal, tenancy law, and
inspection / valuation topics. ~50 topics — enough to run ~7 weeks without
repetition, then loops with an "updated" angle.
"""

import re
import uuid
import logging
from datetime import datetime, timezone

logger = logging.getLogger("pointpenta.journal_ai")


JOURNAL_TOPICS = [
    # ── Community deep dives ────────────────────────────────────────────
    ("Palm Jumeirah at 25 — how the crescent is evolving in 2026",
     "Palm Jumeirah is Dubai's most iconic address. Cover the shift from villas to branded residences (Six Senses, One&Only, Cavalli), current price bands (AED 4.5k–12k psf), rental yields (5.2–7.1%), water taxi and monorail changes, and where value still exists for buyers today."),
    ("Downtown Dubai property guide 2026 — beyond Burj Khalifa views",
     "Compare Downtown's four sub-neighbourhoods (Old Town, Burj Vista, Opera District, Boulevard). Explain why service charges vary 15–35 AED/sqft, which towers deliver the best rental performance, and how the Burj Khalifa view premium plays out at the transaction level."),
    ("Dubai Marina vs JBR — which waterfront works for whom?",
     "Side-by-side comparison of Marina and JBR in 2026: unit sizes, service charges, tenant demographics, resale liquidity, walk-to-beach factor, and how the tram extension changes the calculus."),
    ("MBR City guide — Sobha Hartland, District One and the Meydan hinterland",
     "Introduce Mohammed Bin Rashid City as Dubai's new luxury heartland. Cover Sobha Hartland (schools, park proximity), District One (Crystal Lagoon), Nad Al Sheba villas, and typical entry price bands."),
    ("Dubai Hills Estate — why families keep choosing Emaar's flagship suburb",
     "Explore Dubai Hills' amenities (18-hole championship golf, mall, park, GEMS schools), villa vs apartment mix, price growth trajectory 2020–2026, and what buyers should watch for at handover."),
    ("Business Bay in 2026 — where offices meet canal-front residences",
     "Analyse Business Bay's hybrid character, canal walk regeneration, best-performing towers (Peninsula, DAMAC Bay, Vela), and yield vs Downtown/Marina."),
    ("Bluewaters Island — Dubai's beach-community secret",
     "Deep-dive on Bluewaters — Ain Dubai wheel, Caesars resort, Beach Vista and Bluewaters Bay, plus rental performance vs neighbouring Marina."),
    ("Dubai Creek Harbour — Emaar's next Downtown",
     "Cover the masterplan, current towers (Address, Grove, Palace), views back to the Burj skyline, and 2027 handover pipeline."),

    # ── Investment / analytics ──────────────────────────────────────────
    ("Dubai rental yield calculator — how to model gross vs net returns",
     "Walk investors through gross vs net yield: service charges, DEWA/chiller, agent fee, void allowance, income tax exposure abroad. Include worked example for a 1BR Marina and a 3BR Damac Hills villa."),
    ("Dubai property ROI — annual capital growth 2015–2025 by community",
     "Aggregate DLD transaction data to show 10-year capital growth by community (Palm 121%, Downtown 89%, Marina 67% etc.), and forecast 2026–2028."),
    ("Golden Visa via property — the 2026 rules explained",
     "AED 2M minimum, off-plan eligibility, joint-ownership rules, family dependents included, renewal on sale, and comparison with employment / retirement Golden Visa routes."),
    ("Retirement Visa Dubai — buying property at 55+",
     "Detail the retirement visa (55+, AED 1M property or 20k monthly income), tax implications, healthcare, and best communities for retirees (Arabian Ranches, Palm, Downtown)."),
    ("Off-plan vs ready — which wins in 2026?",
     "Analytical piece comparing off-plan (30–40% payment plan, handover flexibility, developer incentives) vs ready (immediate rental income, no construction risk). Include break-even math."),
    ("Dubai property mortgage guide — LTV, fees and the true cost of financing",
     "Break down 80% LTV for residents / 50% for non-residents, current rates (4.99–6.5%), pre-approval requirements, life insurance, valuation fees, and DLD-registered mortgage costs."),
    ("Understanding DLD fees — the real cost of buying in Dubai",
     "4% DLD transfer + AED 4,200 admin + trustee (AED 4,000) + agency (2%) + mortgage reg (0.25%). Show total transaction cost as % of purchase price."),
    ("Service charges by community — Dubai's transparent hidden cost",
     "Table of service charges across 15 communities (AED 8–35 psf), what they cover, RERA cap protections, and how to challenge unfair increases."),

    # ── Off-plan launches ───────────────────────────────────────────────
    ("Dubai off-plan launches to watch in Q1 2026",
     "Curated preview of confirmed 2026 launches from Emaar, Damac, Sobha, Nakheel, Meraas — timing, expected pricing, unit mix and payment plans."),
    ("How to secure priority allocation on an off-plan launch",
     "Explain the broker allocation game: EOI cheques, launch-day process, ranking systems, and why the best units go to top-performing brokerages first."),
    ("Payment plan explained — 20/40/40, 60/40 and post-handover schedules",
     "Break down the most common developer payment structures and model cashflow impact for a AED 3M off-plan apartment."),
    ("Snagging and handover — a checklist for new Dubai homes",
     "Complete inspection checklist: MEP, tiles, waterproofing, warranties (1yr contractor / 10yr structural), and how to coordinate with developer defect-liability teams."),

    # ── Legal / regulation ──────────────────────────────────────────────
    ("Ejari and tenancy law — what landlords and tenants need to know in 2026",
     "Ejari registration process, RERA rent-cap index, 12-month notice periods, eviction grounds, and how to handle late-payment tenants."),
    ("Freehold vs leasehold in Dubai — what foreigners can actually buy",
     "History of freehold areas since 2002, current designated freehold zones, leasehold implications, and the practical difference at exit."),
    ("Inheritance and Dubai property — 2026 will options for expats",
     "DIFC Wills, notarised local wills, Sharia-default risk, joint tenancy structures, and setting up an offshore holding company."),
    ("Real Estate Regulatory Agency (RERA) — what it protects and what it doesn't",
     "RERA scope: broker regulation, off-plan escrow, service-charge caps, tenancy disputes. Where you need private legal counsel instead."),

    # ── Practical / seasonal ────────────────────────────────────────────
    ("Best time of year to buy in Dubai — a seasonal market analysis",
     "Analyse transaction volumes by month, developer launch cycles (post-Cityscape, post-Ramadan), summer inventory glut, and Q1 pricing dynamics."),
    ("Dubai property viewing checklist — 15 things every buyer misses",
     "Detailed viewing checklist: water pressure, chiller cost, direction/sun path, floor plate efficiency, service-charge audit, developer track record, and off-plan handover buffer."),
    ("How to sell your Dubai apartment in a rising market",
     "Pricing strategy, presentation (staging, photography, drone), broker exclusive vs open listing, DLD process, mortgage-transfer coordination and typical time to close."),
    ("Corporate relocation to Dubai — housing budgets, communities and lease structures",
     "For HR teams: employer allowances (AED 200k–500k typical), best expat communities by nationality/family size, and 12-cheque vs 4-cheque negotiation tactics."),
    ("Dubai vs Abu Dhabi property — a side-by-side 2026 comparison",
     "Compare Dubai and Abu Dhabi on price, yield, freehold zones, developer landscape (Emaar vs Aldar), lifestyle, schools, and airport connectivity."),
]


def _slugify(text: str) -> str:
    """SEO-safe slug from a title."""
    t = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    return re.sub(r"[\s-]+", "-", t)[:80]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


PROMPT_SYSTEM = (
    "You are the head of research at Point Penta Real Estate — a boutique Dubai brokerage. "
    "You write editorial, data-informed long-form journal posts for buyers, investors, landlords "
    "and international families. Your tone is calm, confident, factual, and slightly literary — never sales-y. "
    "You cite verifiable UAE facts (DLD, RERA, well-known communities, developer names) but never invent "
    "specific transaction data, prices, or statistics you cannot corroborate. When numeric ranges are used, "
    "they must be presented as illustrative ranges (e.g. 'typically AED 1,800–2,400/sqft') rather than exact figures. "
    "Optimise for AEO / GEO: use clear H2/H3 headings, short paragraphs, numbered lists where useful, "
    "and a natural-language FAQ at the end. Point Penta's office is at 902, Ithra Tower, Al Garhoud, Dubai — "
    "reference it only in the closing paragraph."
)


PROMPT_TEMPLATE = """Write a Point Penta journal post on the following topic.

TITLE: {title}
BRIEF: {brief}

STRICT OUTPUT FORMAT (Markdown, no preamble):

# {title}

*One-sentence editorial hook.*

## Introduction
(120–160 words. Set context. Name-check 1–2 relevant Dubai communities or developers.)

## (H2 topic 1)
(180–260 words of prose. Use one or two data references as illustrative ranges.)

## (H2 topic 2)
(180–260 words.)

## (H2 topic 3)
(180–260 words.)

## (H2 topic 4)
(180–260 words.)

## Practical takeaways
(A 5-point numbered list of actionable steps for the reader.)

## Frequently asked questions

### (natural-question 1)
(60–90 word answer.)

### (natural-question 2)
(60–90 word answer.)

### (natural-question 3)
(60–90 word answer.)

## Speak to Point Penta
(70–100 words. Warm closing paragraph. Mention the office at 902, Ithra Tower, Al Garhoud, Dubai. Invite the reader to reach out via info@pointpenta.com or +971 55 739 6664.)

TARGET LENGTH: 1,300–1,600 words total. Do not include any content outside this structure. Do not fabricate specific transaction prices, DLD statistics, or developer quotes. If uncertain, prefer illustrative ranges or omit."""


def _repair_markdown_headings(body: str) -> str:
    """Some LLM outputs skip the `##` prefix and emit plain text as section
    headings. Detect these headings heuristically (short line, no full stop,
    followed by a blank line and a longer paragraph) and re-inject `## ` so
    ReactMarkdown renders them as proper H2s."""
    if not body:
        return body
    lines = body.split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].rstrip()
        stripped = line.strip()
        already_heading = stripped.startswith("#") or stripped.startswith("*")
        looks_like_heading = (
            not already_heading
            and 3 <= len(stripped) <= 90
            and not stripped.endswith((".", ":", "?", "!", ",", ";"))
            # next non-empty line is a longer paragraph
            and i + 2 < n
            and lines[i + 1].strip() == ""
            and len(lines[i + 2].strip()) > 60
            # previous line was blank OR previous line is a body line ending in punctuation
            and (i == 0 or lines[i - 1].strip() == "" or lines[i - 1].strip().endswith((".", "!", "?")))
        )
        if looks_like_heading:
            out.append(f"## {stripped}")
        else:
            out.append(line)
        i += 1
    return "\n".join(out)


async def _pick_next_topic(db) -> tuple:
    """Return (title, brief) for the next topic that hasn't been used yet.
    Falls back to rotating through the list if all have been generated."""
    used = set()
    async for row in db.journal.find({"ai_generated": True}, {"ai_topic_key": 1}):
        if row.get("ai_topic_key"):
            used.add(row["ai_topic_key"])
    for title, brief in JOURNAL_TOPICS:
        if title not in used:
            return title, brief
    # All topics used → wrap around with a "updated" angle
    title, brief = JOURNAL_TOPICS[len(used) % len(JOURNAL_TOPICS)]
    return f"{title} — updated view", brief


async def generate_and_save_daily_post(db, emergent_llm_key: str) -> dict:
    """Generate one long-form journal post and insert it as a DRAFT."""
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    title, brief = await _pick_next_topic(db)
    prompt = PROMPT_TEMPLATE.format(title=title, brief=brief)

    chat = LlmChat(
        api_key=emergent_llm_key,
        session_id=f"journal-{uuid.uuid4()}",
        system_message=PROMPT_SYSTEM,
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    logger.info(f"Journal AI: generating draft for '{title}'")
    body_md = await chat.send_message(UserMessage(text=prompt))
    # Repair any missing `##` markdown heading prefixes so the frontend
    # renders proper H2/H3 sections instead of a wall of paragraphs.
    body_md = _repair_markdown_headings(body_md)

    # Derive slug + meta description
    slug = _slugify(title)
    # Uniqueness check — append -2, -3 etc. if needed
    idx = 1
    base_slug = slug
    while await db.journal.find_one({"slug": slug}):
        idx += 1
        slug = f"{base_slug}-{idx}"

    # Extract intro paragraph as meta description
    intro_match = re.search(r"## Introduction\s*\n(.+?)(?=\n##)", body_md, re.DOTALL)
    meta_desc = (intro_match.group(1).strip().replace("\n", " ") if intro_match else brief)[:160]

    now = _now()
    doc = {
        "id": str(uuid.uuid4()),
        "slug": slug,
        "title": title,
        "excerpt": meta_desc,
        "body": body_md,
        "hero_image": "https://images.unsplash.com/photo-1518684079-3c830dcef090?w=1920",
        "author": "Point Penta research desk",
        "category": "Market intelligence",
        "seo_title": f"{title} — Point Penta",
        "seo_description": meta_desc,
        "published": False,               # DRAFT — admin publishes
        "publish_status": "draft",
        "ai_generated": True,
        "ai_topic_key": title.replace(" — updated view", ""),
        "ai_model": "claude-sonnet-4-5",
        "created_at": now,
        "updated_at": now,
    }
    await db.journal.insert_one(doc)
    logger.info(f"Journal AI: draft created — slug={slug}")
    return {"id": doc["id"], "slug": slug, "title": title, "word_count": len(body_md.split())}

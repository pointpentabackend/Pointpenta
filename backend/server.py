from contextlib import asynccontextmanager
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import os
import uuid
import json
import logging
import asyncio
import bcrypt
import jwt
import requests
import resend
from datetime import datetime, timezone, timedelta
from typing import Optional, List

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File, Query, Header
from fastapi.responses import StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr

# ==========================================================================
# Config
# ==========================================================================
JWT_ALGORITHM = "HS256"
STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"
APP_NAME = os.environ.get("APP_NAME", "pointpenta")
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")

# Resend transactional email
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", "Point Penta <noreply@pointpenta.com>")
RESEND_REPLY_TO = os.environ.get("RESEND_REPLY_TO", "info@pointpenta.com")
# Backup admin email that receives password-reset links (helps recover an
# account when the user has lost access to their own inbox).
PASSWORD_RESET_BACKUP_EMAIL = os.environ.get("PASSWORD_RESET_BACKUP_EMAIL", "immuzammil8@gmail.com")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "https://penta-realty-uae.preview.emergentagent.com")
if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="Point Penta Real Estate API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pointpenta")

# ==========================================================================
# Auth utilities
# ==========================================================================
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())

def create_access_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id, "email": email, "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
        "type": "access",
    }
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALGORITHM])
        user = await db.users.find_one({"id": payload["sub"]})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user.pop("_id", None)
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return user

async def require_staff(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") not in ("admin", "agent"):
        raise HTTPException(status_code=403, detail="Staff only")
    return user

# ==========================================================================
# Object storage
# ==========================================================================
storage_key: Optional[str] = None

def init_storage() -> Optional[str]:
    global storage_key
    if storage_key:
        return storage_key
    try:
        resp = requests.post(
            f"{STORAGE_URL}/init",
            json={"emergent_key": EMERGENT_LLM_KEY},
            timeout=30,
        )
        resp.raise_for_status()
        storage_key = resp.json()["storage_key"]
        logger.info("Storage initialized")
        return storage_key
    except Exception as e:
        logger.error(f"Storage init failed: {e}")
        return None

def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    if not key:
        raise HTTPException(500, "Storage not initialized")
    resp = requests.put(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data, timeout=120,
    )
    resp.raise_for_status()
    return resp.json()

def get_object(path: str) -> tuple[bytes, str]:
    key = init_storage()
    if not key:
        raise HTTPException(500, "Storage not initialized")
    resp = requests.get(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key}, timeout=60,
    )
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")

MIME_TYPES = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "webp": "image/webp", "gif": "image/gif", "pdf": "application/pdf",
}

# ==========================================================================
# Models
# ==========================================================================
class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str

class AgentIn(BaseModel):
    email: EmailStr
    password: str
    name: str
    phone: Optional[str] = None
    photo_url: Optional[str] = None
    bio: Optional[str] = None
    languages: Optional[List[str]] = []
    specializations: Optional[List[str]] = []


class AgentUpdate(BaseModel):
    """PATCH-like — all fields optional so partial updates don't wipe columns."""
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    photo_url: Optional[str] = None
    bio: Optional[str] = None
    languages: Optional[List[str]] = None
    specializations: Optional[List[str]] = None
    role: Optional[str] = None
    active: Optional[bool] = None

class ListingIn(BaseModel):
    title: str
    description: str
    listing_type: str
    property_type: str
    price: float
    price_period: Optional[str] = None
    currency: str = "AED"
    bedrooms: int = 0
    bathrooms: int = 0
    area_sqft: float = 0
    community: str
    sub_community: Optional[str] = None
    city: str = "Dubai"
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    amenities: List[str] = []
    features: List[str] = []
    furnished: Optional[str] = None
    view: Optional[str] = None
    developer: Optional[str] = None
    completion_date: Optional[str] = None
    payment_plan: Optional[str] = None
    images: List[str] = []
    floor_plan_url: Optional[str] = None
    brochure_url: Optional[str] = None
    video_url: Optional[str] = None
    tour_url: Optional[str] = None
    faqs: List[dict] = []
    developer_id: Optional[str] = None
    project_id: Optional[str] = None
    reference: Optional[str] = None
    permit_number: Optional[str] = None
    agent_id: Optional[str] = None
    featured: bool = False

class LeadIn(BaseModel):
    name: str
    email: EmailStr
    phone: str
    message: Optional[str] = ""
    listing_id: Optional[str] = None
    source: str = "website"
    interest: Optional[str] = None
    budget: Optional[str] = None

class AreaGuideIn(BaseModel):
    slug: str
    name: str
    tagline: str
    hero_image: str
    intro: str
    lifestyle: str
    connectivity: Optional[str] = None
    schools: Optional[str] = None
    amenities: List[str] = []
    average_price_apartment: Optional[float] = None
    average_price_villa: Optional[float] = None
    average_rent_apartment: Optional[float] = None
    rental_yield: Optional[float] = None
    gallery: List[str] = []
    published: bool = True

class CommunityIn(BaseModel):
    """Rich Communities database model (extends legacy area_guides)."""
    slug: str
    name: str
    emirate: str = "Dubai"
    city: str = "Dubai"
    sub_community: Optional[str] = None
    tagline: Optional[str] = None
    description: Optional[str] = None
    hero_image: Optional[str] = None
    lifestyle: Optional[str] = None
    connectivity: Optional[str] = None
    schools: List[str] = []
    hospitals: List[str] = []
    metro_access: List[str] = []
    bus_access: List[str] = []
    malls: List[str] = []
    beaches: List[str] = []
    parks: List[str] = []
    landmarks: List[str] = []
    amenities: List[str] = []
    average_price_apartment: Optional[float] = None
    average_price_villa: Optional[float] = None
    average_rent_apartment: Optional[float] = None
    rental_yield: Optional[float] = None
    capital_appreciation: Optional[float] = None
    investment_analysis: Optional[str] = None
    investment_score: Optional[float] = None
    family_score: Optional[float] = None
    luxury_score: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    gallery: List[str] = []
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    faqs: List[dict] = []
    related_blog_slugs: List[str] = []
    related_agent_ids: List[str] = []
    publish_status: str = "draft"  # draft | review | published
    featured: bool = False
    import_source: Optional[str] = None

class ProjectIn(BaseModel):
    slug: str
    name: str
    developer_id: Optional[str] = None
    developer_slug: Optional[str] = None
    community: Optional[str] = None
    community_slug: Optional[str] = None
    sub_community: Optional[str] = None
    city: str = "Dubai"
    emirate: str = "Dubai"
    status: str = "off-plan"  # off-plan | under-construction | ready | completed
    handover: Optional[str] = None
    starting_price: Optional[float] = None
    currency: str = "AED"
    unit_types: List[str] = []
    unit_mix: Optional[str] = None
    payment_plan: Optional[str] = None
    amenities: List[str] = []
    nearby_landmarks: List[str] = []
    description: Optional[str] = None
    hero_image: Optional[str] = None
    gallery: List[str] = []
    brochure_url: Optional[str] = None
    floor_plans: List[str] = []
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    faqs: List[dict] = []
    publish_status: str = "draft"  # draft | review | published
    featured: bool = False
    import_source: Optional[str] = None

class ChatIn(BaseModel):
    session_id: str
    message: str

class AIDescribeIn(BaseModel):
    listing: dict

# ==========================================================================
# Helpers
# ==========================================================================
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def clean(doc: dict) -> dict:
    if not doc:
        return doc
    doc.pop("_id", None)
    doc.pop("password_hash", None)
    return doc

# ==========================================================================
# Startup
# ==========================================================================
@app.on_event("startup")
async def startup():
    try:
        await db.users.create_index("email", unique=True)
        await db.listings.create_index("reference")
        await db.listings.create_index("community")
        await db.leads.create_index("email")
        await db.area_guides.create_index("slug", unique=True)
        await db.journal.create_index("slug", unique=True)
        await db.developers.create_index("slug", unique=True)
        await db.projects.create_index("slug", unique=True)
        await db.projects.create_index("developer_id")
        await db.listings.create_index("developer_id")
        await db.listings.create_index("project_id")
        init_storage()
        await seed_admin()
        await seed_demo_content()
        await _migrate_translations_to_draft()
        # Warm the allowed-langs cache from persisted i18n_settings
        await _allowed_langs()
        # One-off migration: publish all 7 UI languages by default. The static
        # `STRINGS` bundle already ships with translations for all 7 languages; the
        # DB switch just controls whether the switcher lets a visitor pick them.
        # Content-level translations (listings/journal) still fall back to English
        # if no per-item translation exists in the DB.
        _settings_doc = await db.i18n_settings.find_one({"_id": "global"}) or {}
        if not _settings_doc.get("ui_langs_bootstrapped"):
            langs_field = _settings_doc.get("langs") or {}
            for _l in ("ar", "ru", "zh", "fr", "ja", "ko"):
                # Only auto-publish if the admin has never touched this lang yet
                # (i.e. it's missing OR still at the default 'draft'/'not_started').
                if langs_field.get(_l) in (None, "draft", "not_started"):
                    langs_field[_l] = "published"
            await db.i18n_settings.update_one(
                {"_id": "global"},
                {"$set": {"langs": langs_field, "ui_langs_bootstrapped": True,
                           "updated_at": now_iso()}},
                upsert=True,
            )
            _invalidate_lang_cache()
            logger.info("i18n: bootstrapped all 7 UI languages as published")
        # Start the daily journal AI generator (07:00 GST)
        _start_journal_scheduler()
        # Crash-recovery: any translation job left in `running`/`queued` from a
        # previous process death (e.g. hot-reload) is stale — mark it failed so
        # the admin UI can surface the actual state and the operator can re-run.
        stale = await db.translation_jobs.update_many(
            {"status": {"$in": ["running", "queued"]}},
            {"$set": {"status": "failed",
                       "error": "process restart — job aborted mid-run; safe to retry (already-translated pairs are skipped)",
                       "completed_at": now_iso()}},
        )
        if stale.modified_count:
            logger.info(f"i18n: marked {stale.modified_count} stale translation job(s) as failed")
    except Exception as e:
        logger.error(f"CRITICAL ERROR during backend startup: {e}")


_scheduler = None


def _start_journal_scheduler():
    """Boot APScheduler with a single job: generate one journal draft daily
    at 07:00 GST. Idempotent — safe to call once per process."""
    global _scheduler
    if _scheduler is not None or not EMERGENT_LLM_KEY:
        return
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        from apscheduler.triggers.cron import CronTrigger
        _scheduler = AsyncIOScheduler(timezone="Asia/Dubai")

        async def _daily_journal_job():
            try:
                from journal_ai import generate_and_save_daily_post
                result = await generate_and_save_daily_post(db, EMERGENT_LLM_KEY)
                logger.info(f"Daily journal draft created: {result}")
            except Exception as e:
                logger.error(f"Daily journal job failed: {e}")

        _scheduler.add_job(_daily_journal_job, CronTrigger(hour=7, minute=0),
                            id="daily_journal", replace_existing=True)
        _scheduler.start()
        logger.info("Journal scheduler started — next run at 07:00 GST")
    except Exception as e:
        logger.error(f"Failed to start journal scheduler: {e}")


async def _migrate_translations_to_draft():
    """One-off migration: any existing translations from earlier machine runs are
    marked as DRAFT so they never reach the public site until an admin publishes them.
    Safe to re-run — idempotent."""
    for coll_name in ("listings", "projects", "area_guides", "journal"):
        coll = getattr(db, coll_name)
        async for doc in coll.find({"translations": {"$exists": True}}):
            translations = doc.get("translations") or {}
            changed = False
            for lang, block in list(translations.items()):
                if not isinstance(block, dict):
                    continue
                if "_status" not in block:
                    block["_status"] = "draft"
                    block["_source"] = block.get("_source", "machine")
                    changed = True
            if changed:
                await coll.update_one({"_id": doc["_id"]}, {"$set": {"translations": translations}})
    # Also migrate rental visibility — any existing listing_type='rent' without a
    # `visibility` field defaults to admin_only per the new policy.
    await db.listings.update_many(
        {"listing_type": "rent", "visibility": {"$exists": False}},
        {"$set": {"visibility": "admin_only"}},
    )

async def seed_admin():
    # One-off migration: consolidate legacy @pointpenta.ae users into @pointpenta.com.
    # If the .com twin already exists, delete the redundant .ae row. Otherwise
    # rename in-place. Collect emails first to avoid mutating the cursor.
    legacy_emails = [u["email"] async for u in db.users.find(
        {"email": {"$regex": "@pointpenta\\.ae$"}}, {"email": 1})]
    for old_email in legacy_emails:
        new_email = old_email.replace("@pointpenta.ae", "@pointpenta.com")
        if await db.users.find_one({"email": new_email}):
            await db.users.delete_one({"email": old_email})
        else:
            await db.users.update_one({"email": old_email},
                                        {"$set": {"email": new_email}})

    admin_email = os.environ.get("ADMIN_EMAIL", "admin@pointpenta.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "name": "Point Penta Admin",
            "role": "admin",
            "created_at": now_iso(),
        })
        logger.info(f"Seeded admin {admin_email}")
    elif not verify_password(admin_password, existing["password_hash"]):
        await db.users.update_one(
            {"email": admin_email},
            {"$set": {"password_hash": hash_password(admin_password)}},
        )

    agent_email = os.environ.get("AGENT_EMAIL", "sarah@pointpenta.com")
    agent_password = os.environ.get("AGENT_PASSWORD", "agent123")
    agent = await db.users.find_one({"email": agent_email})
    if agent is None:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": agent_email,
            "password_hash": hash_password(agent_password),
            "name": "Sarah Whitfield",
            "role": "agent",
            "phone": "+971 55 739 6664",
            "photo_url": "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=600",
            "bio": "Sarah leads Point Penta's Palm Jumeirah and Downtown desk with over a decade of luxury sales experience.",
            "languages": ["English", "French"],
            "specializations": ["Luxury villas", "Off-plan", "Palm Jumeirah"],
            "created_at": now_iso(),
        })

    # Seed additional agents
    from seed_data import DEMO_AGENTS
    for extra in DEMO_AGENTS:
        if not await db.users.find_one({"email": extra["email"]}):
            await db.users.insert_one({
                "id": str(uuid.uuid4()),
                "email": extra["email"],
                "password_hash": hash_password(extra["password"]),
                "name": extra["name"],
                "role": "agent",
                "phone": extra.get("phone"),
                "photo_url": extra.get("photo_url"),
                "bio": extra.get("bio"),
                "languages": extra.get("languages", []),
                "specializations": extra.get("specializations", []),
                "created_at": now_iso(),
            })

async def seed_demo_content():
    from seed_data import DEMO_LISTINGS, DEMO_AREAS, DEMO_JOURNAL, DEMO_PROJECTS, DEMO_TESTIMONIALS, DEMO_FAQS

    # Community-name → (lat, lng) used to enrich projects & communities with coords
    # so the interactive Dubai map has visible pins out-of-the-box.
    COMMUNITY_COORDS = {
        "Downtown Dubai": (25.1972, 55.2744),
        "Palm Jumeirah": (25.1124, 55.1390),
        "Dubai Marina": (25.0805, 55.1403),
        "Business Bay": (25.1849, 55.2650),
        "MBR City": (25.1650, 55.3040),
        "DIFC": (25.2138, 55.2810),
        "Bluewaters Island": (25.0787, 55.1237),
        "Dubai Creek Harbour": (25.2011, 55.3450),
        "Damac Hills": (25.0270, 55.2570),
        "JVC": (25.0521, 55.2093),
        "Jumeirah Village Circle": (25.0521, 55.2093),
        "Yas Island": (24.4696, 54.6046),
        "Arabian Ranches": (25.0475, 55.2673),
        "City Walk": (25.2079, 55.2620),
        "La Mer": (25.2260, 55.2570),
        "Deira Islands": (25.2879, 55.3400),
    }
    COMMUNITY_SCORES = {
        # investment, family, luxury (0-10)
        "Downtown Dubai": (9.4, 7.1, 9.6),
        "Palm Jumeirah": (8.6, 8.4, 9.8),
        "Dubai Marina": (9.0, 7.6, 8.6),
        "Business Bay": (8.5, 6.8, 7.8),
        "MBR City": (8.9, 9.1, 9.3),
        "DIFC": (9.1, 6.5, 9.4),
        "Bluewaters Island": (8.2, 8.2, 9.2),
        "Dubai Creek Harbour": (9.0, 8.6, 8.8),
        "Damac Hills": (7.4, 9.2, 8.0),
        "JVC": (7.8, 7.9, 6.4),
        "Jumeirah Village Circle": (7.8, 7.9, 6.4),
        "Yas Island": (7.9, 8.8, 8.2),
        "Arabian Ranches": (7.6, 9.4, 8.4),
    }

    # Developers — UAE_DEVELOPERS is the source of truth.
    # One-off migration: purge the 8 legacy DEMO_DEVELOPERS rows that carried
    # no `emirate` field (they duplicated the properly-structured UAE roster).
    # Legacy slugs `emaar`, `damac`, `sobha`, `aldar` were renamed to
    # `emaar-properties`, `damac-properties`, `sobha-realty`, `aldar-properties`.
    # `nakheel`, `meraas`, `select-group` share the same slug in both — the
    # legacy row is deleted so UAE_DEVELOPERS below re-populates with the
    # complete metadata (emirate, headquarters, logo, description).
    # `meydan` is deprecated and removed entirely (not in UAE 87 roster).
    LEGACY_DEV_SLUGS = ["emaar", "damac", "sobha", "aldar", "meydan",
                        "nakheel", "meraas", "select-group"]
    await db.developers.delete_many({
        "slug": {"$in": LEGACY_DEV_SLUGS},
        "$or": [{"emirate": None}, {"emirate": {"$exists": False}}],
    })

    # Full UAE developers roster (87) — idempotent, only adds missing slugs.
    from uae_developers import UAE_DEVELOPERS
    for d in UAE_DEVELOPERS:
        if not await db.developers.find_one({"slug": d["slug"]}):
            await db.developers.insert_one({"id": str(uuid.uuid4()), "created_at": now_iso(), **d})

    # Self-heal: any developer row missing core fields (emirate, headquarters,
    # description, logo) gets its fields backfilled from UAE_DEVELOPERS. This
    # protects against accidental full-replace PUTs (e.g. from testing) that
    # wipe out fields that were not re-submitted by the client.
    _uae_by_slug = {d["slug"]: d for d in UAE_DEVELOPERS}
    async for existing in db.developers.find({}, {"slug": 1, "emirate": 1,
                                                    "headquarters": 1,
                                                    "description": 1,
                                                    "logo": 1}):
        src = _uae_by_slug.get(existing.get("slug"))
        if not src:
            continue
        patch = {}
        for k in ("emirate", "emirates_of_operation", "headquarters",
                   "description", "logo", "website", "year_established"):
            if not existing.get(k) and src.get(k):
                patch[k] = src[k]
        if patch:
            await db.developers.update_one({"_id": existing["_id"]},
                                             {"$set": patch})

    # Projects — legacy DEMO_PROJECTS are purged in favor of the curated
    # UAE_FLAGSHIP_PROJECTS list (2026 handovers + famous off-plan).
    # One-off migration: remove synthetic sample projects that no longer
    # belong (they had thin data and stale references). Runs once via flag.
    _proj_migration = await db.i18n_settings.find_one({"_id": "flagship_projects_migration"})
    if not _proj_migration:
        legacy_slugs = [p["slug"] for p in DEMO_PROJECTS]
        await db.projects.delete_many({"slug": {"$in": legacy_slugs}})
        await db.i18n_settings.update_one(
            {"_id": "flagship_projects_migration"},
            {"$set": {"done": True, "at": now_iso()}},
            upsert=True,
        )
        logger.info(f"projects: purged {len(legacy_slugs)} legacy DEMO projects")

    # Seed UAE_FLAGSHIP_PROJECTS — 2026 handovers + flagship off-plan mandates.
    from uae_projects import UAE_FLAGSHIP_PROJECTS
    for p in UAE_FLAGSHIP_PROJECTS:
        if not await db.projects.find_one({"slug": p["slug"]}):
            dev = await db.developers.find_one({"slug": p["developer_slug"]})
            # Resolve community centroid via _auto_fill_project_coords helper
            doc = {
                "id": str(uuid.uuid4()),
                "created_at": now_iso(),
                "developer_id": dev["id"] if dev else None,
                **p,
            }
            doc = await _auto_fill_project_coords(doc)
            await db.projects.insert_one(doc)

    # Rotate the properties across all agents so team pages get inventory
    agents = [x async for x in db.users.find({"role": {"$in": ["agent", "admin"]}})]
    agent_ids = [a["id"] for a in agents] or [None]

    for i, lst in enumerate(DEMO_LISTINGS):
        exists = await db.listings.find_one({"reference": lst["reference"]})
        if not exists:
            dev = await db.developers.find_one({"slug": lst.get("developer_slug")}) if lst.get("developer_slug") else None
            proj = await db.projects.find_one({"slug": lst.get("project_slug")}) if lst.get("project_slug") else None
            doc = {
                "id": str(uuid.uuid4()),
                "status": "published",
                "agent_id": agent_ids[i % len(agent_ids)],
                "developer_id": dev["id"] if dev else None,
                "project_id": proj["id"] if proj else None,
                "views": 0,
                "created_at": now_iso(),
                "updated_at": now_iso(),
                **lst,
            }
            await db.listings.insert_one(doc)

    # One-off community content backfill: many UAE community rows were seeded
    # with just name + slug (no intro/lifestyle/description). Auto-generate
    # sensible editorial fallbacks so the /areas/<slug> pages don't render empty.
    _content_mig = await db.i18n_settings.find_one({"_id": "community_content_backfill_v2"})
    if not _content_mig:
        _backfill_count = 0
        async for c_ in db.area_guides.find({}):
            patch = {}
            name = c_.get("name", "this community")
            emirate = c_.get("emirate", "the UAE")
            tagline = c_.get("tagline") or f"A curated {name} guide from Point Penta."
            if not c_.get("tagline"):
                patch["tagline"] = tagline
            if not c_.get("intro"):
                patch["intro"] = (
                    f"{name} is one of {emirate}'s most sought-after residential communities, "
                    f"combining well-planned architecture, mature amenities and strong long-term "
                    f"investment fundamentals. Point Penta advisors regularly transact here — enquire "
                    f"below for a live inventory list, comparable market analysis and the current "
                    f"pricing band."
                )
            if not c_.get("description"):
                patch["description"] = (
                    f"{tagline} Located in {emirate}, {name} offers a balanced mix of apartments, "
                    f"townhouses and villas across multiple sub-communities. Residents enjoy proximity "
                    f"to major road networks, quality schooling, retail centres and healthcare — "
                    f"all drivers of the community's sustained capital appreciation."
                )
            if not c_.get("lifestyle"):
                patch["lifestyle"] = (
                    f"Lifestyle in {name} blends convenience with quiet residential streets. Expect "
                    f"neighbourhood cafés and gyms within walking distance, community parks for young "
                    f"families, and easy weekend access to the wider {emirate} coastline."
                )
            if not c_.get("connectivity"):
                patch["connectivity"] = (
                    f"{name} is well served by Sheikh Zayed Road and major arterials, with typical "
                    f"drive-times of 15–30 minutes to Dubai International Airport, Downtown and DIFC. "
                    f"Public transport coverage depends on the sub-community."
                )
            if patch:
                patch["updated_at"] = now_iso()
                await db.area_guides.update_one({"_id": c_["_id"]}, {"$set": patch})
                _backfill_count += 1
        await db.i18n_settings.update_one(
            {"_id": "community_content_backfill_v2"},
            {"$set": {"done": True, "count": _backfill_count, "at": now_iso()}},
            upsert=True,
        )
        logger.info(f"communities: backfilled {_backfill_count} rows with intro/description/lifestyle")

    for area in DEMO_AREAS:
        if not await db.area_guides.find_one({"slug": area["slug"]}):
            coords = COMMUNITY_COORDS.get(area.get("name", ""), (None, None))
            scores = COMMUNITY_SCORES.get(area.get("name", ""), (None, None, None))
            await db.area_guides.insert_one({
                "id": str(uuid.uuid4()), "created_at": now_iso(),
                "emirate": "Dubai", "city": "Dubai",
                "latitude": coords[0], "longitude": coords[1],
                "investment_score": scores[0], "family_score": scores[1], "luxury_score": scores[2],
                "publish_status": "published",
                **area,
            })
        else:
            # Backfill coords, scores and publish_status for legacy rows so map + admin views work
            existing = await db.area_guides.find_one({"slug": area["slug"]})
            upd: dict = {}
            if existing.get("latitude") is None and area.get("name") in COMMUNITY_COORDS:
                c = COMMUNITY_COORDS[area["name"]]
                upd["latitude"], upd["longitude"] = c[0], c[1]
            if existing.get("investment_score") is None and area.get("name") in COMMUNITY_SCORES:
                s = COMMUNITY_SCORES[area["name"]]
                upd["investment_score"], upd["family_score"], upd["luxury_score"] = s
            if not existing.get("publish_status"):
                upd["publish_status"] = "published" if existing.get("published", True) else "draft"
            if not existing.get("emirate"):
                upd["emirate"] = "Dubai"
                upd["city"] = "Dubai"
            if upd:
                await db.area_guides.update_one({"slug": area["slug"]}, {"$set": upd})
    for post in DEMO_JOURNAL:
        if not await db.journal.find_one({"slug": post["slug"]}):
            await db.journal.insert_one({"id": str(uuid.uuid4()), "created_at": now_iso(), **post})

    # Seed the full UAE communities database (idempotent — only inserts missing slugs)
    from uae_communities import UAE_COMMUNITIES
    for c in UAE_COMMUNITIES:
        if not await db.area_guides.find_one({"slug": c["slug"]}):
            await db.area_guides.insert_one({
                "id": str(uuid.uuid4()), "created_at": now_iso(),
                **c,
            })
    for t in DEMO_TESTIMONIALS:
        if not await db.testimonials.find_one({"quote": t["quote"]}):
            await db.testimonials.insert_one({"id": str(uuid.uuid4()), "created_at": now_iso(), **t})
    for f in DEMO_FAQS:
        if not await db.faqs.find_one({"q": f["q"]}):
            await db.faqs.insert_one({"id": str(uuid.uuid4()), "created_at": now_iso(), **f})

    # Default email templates so agents can send emails immediately
    DEFAULT_EMAIL_TEMPLATES = [
        {
            "name": "Welcome — new enquiry",
            "category": "welcome",
            "subject": "Thank you for your enquiry — Point Penta",
            "body": "Dear {{name}},\n\nThank you for reaching out to Point Penta about {{listing_title}}. I'm {{agent_name}} and I will be your advisor throughout this process.\n\nI'll shortlist a few options that match your brief and follow up within 24 hours. In the meantime, please let me know your preferred time for a call or a viewing.\n\nWarm regards,\n{{agent_name}}\nPoint Penta Real Estate\n902, Ithra Tower, Al Garhoud, Dubai, UAE",
            "variables": ["name", "listing_title", "agent_name"],
        },
        {
            "name": "Viewing confirmation",
            "category": "viewing",
            "subject": "Viewing confirmed — {{listing_title}}",
            "body": "Dear {{name}},\n\nYour viewing of {{listing_title}} is confirmed. I'll meet you on-site. Please bring a valid passport or Emirates ID for building security.\n\nIf your plans change, WhatsApp me on the number in my signature and I'll rearrange in minutes.\n\nBest,\n{{agent_name}}",
            "variables": ["name", "listing_title", "agent_name"],
        },
        {
            "name": "Follow-up after viewing",
            "category": "followup",
            "subject": "How did the viewing feel?",
            "body": "Dear {{name}},\n\nThank you for your time yesterday. I'd love to hear your honest thoughts on {{listing_title}} — what worked, what didn't, and whether you'd like me to line up a second visit or explore alternatives in the same community.\n\nI'll send a curated shortlist tomorrow morning based on your feedback.\n\nKind regards,\n{{agent_name}}",
            "variables": ["name", "listing_title", "agent_name"],
        },
        {
            "name": "Pricing & payment plan",
            "category": "pricing",
            "subject": "Payment plan and total costs — {{listing_title}}",
            "body": "Dear {{name}},\n\nPlease find below a summary of the payment plan and one-off transaction costs for {{listing_title}}. I have modelled two scenarios — full cash and 80/20 payment plan — so you can compare cashflow at handover.\n\nHappy to jump on a quick call to walk through the numbers.\n\nRegards,\n{{agent_name}}",
            "variables": ["name", "listing_title", "agent_name"],
        },
        {
            "name": "Offer submitted",
            "category": "closing",
            "subject": "Your offer has been submitted",
            "body": "Dear {{name}},\n\nYour offer on {{listing_title}} has been submitted to the seller's side. I'll update you the moment I have a response — typically within 24-48 hours.\n\nBest,\n{{agent_name}}",
            "variables": ["name", "listing_title", "agent_name"],
        },
    ]
    for t in DEFAULT_EMAIL_TEMPLATES:
        if not await db.email_templates.find_one({"name": t["name"]}):
            await db.email_templates.insert_one({"id": str(uuid.uuid4()), "created_at": now_iso(), **t})

    # One-off migration: the "Welcome — new enquiry" body was updated in code
    # to reference the new office address (Ithra Tower, Al Garhoud). Because
    # the seeder above is insert-only, existing DB rows still hold the old
    # address string. Force-update the body in place if it's out of date.
    _welcome = next(t for t in DEFAULT_EMAIL_TEMPLATES if t["name"] == "Welcome — new enquiry")
    await db.email_templates.update_one(
        {"name": _welcome["name"], "body": {"$not": {"$regex": "Ithra Tower"}}},
        {"$set": {"body": _welcome["body"], "subject": _welcome["subject"],
                   "updated_at": now_iso()}},
    )

# ==========================================================================
# Rental inventory (ADMIN-ONLY unless explicitly published to public)
# ==========================================================================
@api_router.get("/admin/rentals")
async def admin_list_rentals(status: Optional[str] = None,
                             community: Optional[str] = None,
                             visibility: Optional[str] = None,
                             user: dict = Depends(require_staff)):
    query: dict = {"listing_type": "rent"}
    if status:
        query["status"] = status
    if community:
        query["community"] = {"$regex": f"^{community}$", "$options": "i"}
    if visibility:
        query["visibility"] = visibility
    items = [clean(x) async for x in db.listings.find(query).sort("created_at", -1)]
    return {"total": len(items), "items": items}


@api_router.post("/admin/rentals/{listing_id}/visibility")
async def admin_toggle_rental_visibility(listing_id: str,
                                         visibility: str = Query(..., pattern="^(public|admin_only)$"),
                                         user: dict = Depends(require_admin)):
    r = await db.listings.update_one(
        {"id": listing_id, "listing_type": "rent"},
        {"$set": {"visibility": visibility, "updated_at": now_iso()}},
    )
    if r.matched_count == 0:
        raise HTTPException(404, "Rental not found")
    return {"ok": True, "visibility": visibility}


# ==========================================================================
# Auth
# ==========================================================================
@api_router.post("/auth/login")
async def login(payload: LoginIn, response: Response):
    email = payload.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user["id"], user["email"], user["role"])
    response.set_cookie(
        key="access_token", value=token, httponly=True,
        secure=True, samesite="none", max_age=43200, path="/",
    )
    return {"token": token, "user": clean(user)}

@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    return {"ok": True}


@api_router.post("/auth/forgot-password")
async def forgot_password(payload: ForgotPasswordIn):
    """Issue a one-shot 60-minute reset token. Always returns 200 (so the
    endpoint cannot be used to enumerate registered emails). Sends a reset link
    to the user's own email AND to the configured backup admin address so
    account recovery is possible even if the user has lost mailbox access."""
    import secrets
    import hashlib
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email})
    if user:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        # Invalidate any prior unused tokens for this user
        await db.password_reset_tokens.update_many(
            {"user_id": user["id"], "used": False},
            {"$set": {"used": True, "invalidated_at": now_iso()}},
        )
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=60)).isoformat()
        await db.password_reset_tokens.insert_one({
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "email": email,
            "token_hash": token_hash,
            "used": False,
            "expires_at": expires_at,
            "created_at": now_iso(),
        })
        reset_url = f"{FRONTEND_URL.rstrip('/')}/reset-password?token={raw_token}"
        subject = "Reset your Point Penta password"
        text_body = (
            f"Hi {user.get('name') or 'there'},\n\n"
            f"We received a request to reset the Point Penta account for {email}. "
            f"Use the link below within the next 60 minutes to choose a new password.\n\n"
            f"{reset_url}\n\n"
            f"If you didn't request this reset, you can safely ignore this email — "
            f"your password will not change.\n\n"
            f"— Point Penta Real Estate\n"
            f"902, Ithra Tower, Al Garhoud, Dubai · +971 55 739 6664"
        )
        html_body = _body_to_html(text_body)
        # Always CC the backup admin address so account recovery is possible
        # even when the user's mailbox is unreachable.
        recipients = [email]
        if PASSWORD_RESET_BACKUP_EMAIL and PASSWORD_RESET_BACKUP_EMAIL.lower() != email:
            recipients.append(PASSWORD_RESET_BACKUP_EMAIL)
        # Log server-side so admins can retrieve the URL if Resend fails
        # (e.g. domain not verified in test mode).
        logger.info(f"Password reset issued for {email} → {reset_url}")
        if RESEND_API_KEY:
            for to in recipients:
                try:
                    await _dispatch_via_resend(to_email=to, subject=subject,
                                                 html_body=html_body, text_body=text_body)
                except Exception as e:
                    logger.error(f"Password-reset email to {to} failed: {e}")
    return {"ok": True, "detail": "If the account exists, a reset link has been sent."}


@api_router.post("/auth/reset-password")
async def reset_password(payload: ResetPasswordIn, request: Request):
    """Consume a reset token and update the user's password."""
    import hashlib
    if len(payload.new_password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    record = await db.password_reset_tokens.find_one({"token_hash": token_hash, "used": False})
    if not record:
        raise HTTPException(400, "Reset link is invalid or has already been used")
    # Expiry check
    try:
        exp = datetime.fromisoformat(record["expires_at"])
        if exp < datetime.now(timezone.utc):
            raise HTTPException(400, "Reset link has expired — please request a new one")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Reset link is invalid")
    user = await db.users.find_one({"id": record["user_id"]})
    if not user:
        raise HTTPException(400, "Reset link is invalid")
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"password_hash": hash_password(payload.new_password),
                   "password_reset_at": now_iso()}},
    )
    await db.password_reset_tokens.update_one(
        {"_id": record["_id"]},
        {"$set": {"used": True, "used_at": now_iso()}},
    )
    logger.info(f"Password reset completed for user {user['email']}")
    # Security notification: if the user whose password just changed is an
    # admin, alert the backup security mailbox with request metadata.
    await _notify_admin_password_changed(
        user=user, source="self-serve reset (/auth/reset-password)", request=request,
    )
    return {"ok": True, "email": user["email"]}

@api_router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return user

# ==========================================================================
# Listings
# ==========================================================================
@api_router.get("/listings")
async def list_listings(
    listing_type: Optional[str] = None,
    property_type: Optional[str] = None,
    community: Optional[str] = None,
    emirate: Optional[str] = None,
    developer_id: Optional[str] = None,
    bedrooms_min: Optional[int] = None,
    bathrooms_min: Optional[int] = None,
    price_min: Optional[float] = None,
    price_max: Optional[float] = None,
    area_min: Optional[float] = None,
    area_max: Optional[float] = None,
    furnishing: Optional[str] = None,
    view: Optional[str] = None,
    featured: Optional[bool] = None,
    status: str = "published",
    q: Optional[str] = None,
    limit: int = 60,
    skip: int = 0,
    lang: Optional[str] = None,
):
    query: dict = {"status": status}
    if listing_type == "rent":
        query["visibility"] = "public"
    else:
        query["visibility"] = {"$ne": "admin_only"}
    if listing_type:
        query["listing_type"] = listing_type
    if property_type:
        query["property_type"] = property_type
    if community:
        query["community"] = {"$regex": f"^{community}$", "$options": "i"}
    if emirate:
        query["emirate"] = {"$regex": f"^{emirate}$", "$options": "i"}
    if developer_id:
        query["developer_id"] = developer_id
    if bedrooms_min is not None:
        query["bedrooms"] = {"$gte": bedrooms_min}
    if bathrooms_min is not None:
        query["bathrooms"] = {"$gte": bathrooms_min}
    if price_min is not None or price_max is not None:
        pr: dict = {}
        if price_min is not None:
            pr["$gte"] = price_min
        if price_max is not None:
            pr["$lte"] = price_max
        query["price"] = pr
    if area_min is not None or area_max is not None:
        ar: dict = {}
        if area_min is not None:
            ar["$gte"] = area_min
        if area_max is not None:
            ar["$lte"] = area_max
        query["area_sqft"] = ar
    if furnishing:
        query["furnishing"] = {"$regex": f"^{furnishing}$", "$options": "i"}
    if view:
        # Substring match — the DB stores views as tags or free-text
        query["view"] = {"$regex": view, "$options": "i"}
    if featured is not None:
        query["featured"] = featured
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"community": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
        ]
    total = await db.listings.count_documents(query)
    cursor = db.listings.find(query).sort("created_at", -1).skip(skip).limit(limit)
    _al = await _allowed_langs()
    items = [clean(_apply_translation(x, lang, "listing", _al)) async for x in cursor]
    return {"total": total, "items": items}

@api_router.get("/listings/{listing_id}")
async def get_listing(listing_id: str, lang: Optional[str] = None):
    doc = await db.listings.find_one({"id": listing_id})
    if not doc:
        raise HTTPException(404, "Listing not found")
    # Rentals marked admin-only are not accessible via the public endpoint
    if doc.get("listing_type") == "rent" and doc.get("visibility", "admin_only") != "public":
        raise HTTPException(404, "Listing not found")
    # Enrich with developer / project slugs for cross-linking
    if doc.get("developer_id"):
        dev = await db.developers.find_one({"id": doc["developer_id"]}, {"slug": 1, "name": 1})
        if dev:
            doc["developer_slug"] = dev.get("slug")
            doc["developer_name"] = dev.get("name")
    if doc.get("project_id"):
        proj = await db.projects.find_one({"id": doc["project_id"]}, {"slug": 1, "name": 1})
        if proj:
            doc["project_slug"] = proj.get("slug")
            doc["project_name"] = proj.get("name")
    # Fire-and-forget view increment (used for analytics)
    await db.listings.update_one({"id": listing_id}, {"$inc": {"views": 1}})
    return clean(_apply_translation(doc, lang, "listing", await _allowed_langs()))

@api_router.post("/listings")
async def create_listing(payload: ListingIn, user: dict = Depends(require_staff)):
    ref = payload.reference or f"PP-{str(uuid.uuid4())[:8].upper()}"
    doc = {
        "id": str(uuid.uuid4()),
        "status": "pending" if user["role"] == "agent" else "published",
        "created_at": now_iso(),
        "updated_at": now_iso(),
        **payload.model_dump(),
        "reference": ref,
        "agent_id": payload.agent_id or user["id"],
    }
    await db.listings.insert_one(doc)
    return clean(doc)

@api_router.put("/listings/{listing_id}")
async def update_listing(listing_id: str, payload: ListingIn, user: dict = Depends(require_staff)):
    doc = await db.listings.find_one({"id": listing_id})
    if not doc:
        raise HTTPException(404, "Not found")
    if user["role"] == "agent" and doc.get("agent_id") != user["id"]:
        raise HTTPException(403, "Not owner")
    updates = payload.model_dump()
    updates["updated_at"] = now_iso()
    await db.listings.update_one({"id": listing_id}, {"$set": updates})
    doc = await db.listings.find_one({"id": listing_id})
    return clean(doc)

@api_router.post("/listings/{listing_id}/publish")
async def publish_listing(listing_id: str, user: dict = Depends(require_admin)):
    await db.listings.update_one(
        {"id": listing_id},
        {"$set": {"status": "published", "updated_at": now_iso()}},
    )
    return {"ok": True}

@api_router.post("/listings/{listing_id}/archive")
async def archive_listing(listing_id: str, user: dict = Depends(require_admin)):
    await db.listings.update_one(
        {"id": listing_id},
        {"$set": {"status": "archived", "updated_at": now_iso()}},
    )
    return {"ok": True}

@api_router.delete("/listings/{listing_id}")
async def delete_listing(listing_id: str, user: dict = Depends(require_admin)):
    await db.listings.delete_one({"id": listing_id})
    return {"ok": True}

@api_router.get("/admin/listings")
async def admin_list(user: dict = Depends(require_staff), status: Optional[str] = None):
    query: dict = {}
    if status:
        query["status"] = status
    if user["role"] == "agent":
        query["agent_id"] = user["id"]
    items = [clean(x) async for x in db.listings.find(query).sort("created_at", -1)]
    return {"items": items}

# ==========================================================================
# Leads
# ==========================================================================
@api_router.post("/leads")
async def create_lead(payload: LeadIn):
    doc = {
        "id": str(uuid.uuid4()),
        "stage": "new",
        "created_at": now_iso(),
        "updated_at": now_iso(),
        **payload.model_dump(),
    }
    if payload.listing_id:
        listing = await db.listings.find_one({"id": payload.listing_id})
        if listing:
            doc["assigned_agent_id"] = listing.get("agent_id")
            doc["listing_title"] = listing.get("title")
    await db.leads.insert_one(doc)
    # Fan-out notification (in-app; email/whatsapp integrations pluggable)
    await db.notifications.insert_one({
        "id": str(uuid.uuid4()),
        "type": "lead",
        "title": f"New enquiry from {payload.name}",
        "body": (payload.message or "")[:200],
        "lead_id": doc["id"],
        "listing_id": payload.listing_id,
        "read": False,
        "created_at": now_iso(),
    })
    return clean(doc)

@api_router.get("/admin/leads")
async def admin_leads(user: dict = Depends(require_staff)):
    query: dict = {}
    if user["role"] == "agent":
        query["assigned_agent_id"] = user["id"]
    items = [clean(x) async for x in db.leads.find(query).sort("created_at", -1)]
    return {"items": items}

@api_router.put("/admin/leads/{lead_id}")
async def update_lead(lead_id: str, updates: dict, user: dict = Depends(require_staff)):
    allowed = {"stage", "notes", "assigned_agent_id", "next_action_at"}
    upd = {k: v for k, v in updates.items() if k in allowed}
    upd["updated_at"] = now_iso()
    await db.leads.update_one({"id": lead_id}, {"$set": upd})
    doc = await db.leads.find_one({"id": lead_id})
    return clean(doc)

# ==========================================================================
# Areas
# ==========================================================================
@api_router.get("/areas")
async def list_areas(lang: Optional[str] = None):
    _al = await _allowed_langs()
    items = [clean(_apply_translation(x, lang, "community", _al)) async for x in db.area_guides.find({"published": True}).sort("name", 1)]
    return {"items": items}

@api_router.get("/areas/{slug}")
async def get_area(slug: str, lang: Optional[str] = None):
    doc = await db.area_guides.find_one({"slug": slug})
    if not doc:
        raise HTTPException(404, "Area not found")
    return clean(_apply_translation(doc, lang, "community", await _allowed_langs()))

@api_router.post("/areas")
async def create_area(payload: AreaGuideIn, user: dict = Depends(require_admin)):
    doc = {"id": str(uuid.uuid4()), "created_at": now_iso(), **payload.model_dump()}
    await db.area_guides.insert_one(doc)
    return clean(doc)

@api_router.put("/areas/{slug}")
async def update_area(slug: str, payload: AreaGuideIn, user: dict = Depends(require_admin)):
    await db.area_guides.update_one({"slug": slug}, {"$set": payload.model_dump()})
    return clean(await db.area_guides.find_one({"slug": slug}))

# ==========================================================================
# Journal
# ==========================================================================
@api_router.get("/journal")
async def list_journal(lang: Optional[str] = None):
    _al = await _allowed_langs()
    items = [clean(_apply_translation(x, lang, "journal", _al)) async for x in db.journal.find({"published": True}).sort("created_at", -1)]
    return {"items": items}

@api_router.get("/journal/{slug}")
async def get_journal(slug: str, lang: Optional[str] = None):
    doc = await db.journal.find_one({"slug": slug})
    if not doc:
        raise HTTPException(404, "Not found")
    return clean(_apply_translation(doc, lang, "journal", await _allowed_langs()))


# --- Admin: journal drafts + AI generation ---------------------------------
@api_router.get("/admin/journal")
async def admin_list_journal(user: dict = Depends(require_staff)):
    items = [clean(x) async for x in db.journal.find().sort("created_at", -1)]
    return {"total": len(items), "items": items}


@api_router.post("/admin/journal/generate")
async def admin_generate_journal(user: dict = Depends(require_admin)):
    """Manually trigger the daily journal generator (creates one new draft)."""
    from journal_ai import generate_and_save_daily_post
    if not EMERGENT_LLM_KEY:
        raise HTTPException(503, "EMERGENT_LLM_KEY not configured")
    try:
        result = await generate_and_save_daily_post(db, EMERGENT_LLM_KEY)
        return {"ok": True, **result}
    except Exception as e:
        logger.error(f"Manual journal generate failed: {e}")
        raise HTTPException(500, f"Generation failed: {str(e)[:180]}")


class JournalUpdate(BaseModel):
    title: Optional[str] = None
    excerpt: Optional[str] = None
    body: Optional[str] = None
    hero_image: Optional[str] = None
    category: Optional[str] = None
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    publish_status: Optional[str] = None
    published: Optional[bool] = None
    featured: Optional[bool] = None


@api_router.put("/admin/journal/{slug}")
async def admin_update_journal(slug: str, payload: JournalUpdate, user: dict = Depends(require_admin)):
    existing = await db.journal.find_one({"slug": slug})
    if not existing:
        raise HTTPException(404, "Journal post not found")
    upd = payload.model_dump(exclude_unset=True)
    if "publish_status" in upd and "published" not in upd:
        upd["published"] = upd["publish_status"] == "published"
    upd["updated_at"] = now_iso()
    await db.journal.update_one({"slug": slug}, {"$set": upd})
    return clean(await db.journal.find_one({"slug": slug}))


@api_router.delete("/admin/journal/{slug}")
async def admin_delete_journal(slug: str, user: dict = Depends(require_admin)):
    r = await db.journal.delete_one({"slug": slug})
    if r.deleted_count == 0:
        raise HTTPException(404, "Journal post not found")
    return {"ok": True}

# ==========================================================================
# Agents / Team
# ==========================================================================
@api_router.get("/agents")
async def list_agents():
    items = []
    async for x in db.users.find({"role": {"$in": ["agent", "admin"]}}):
        items.append(clean(x))
    return {"items": items}

@api_router.get("/agents/{agent_id}")
async def get_agent(agent_id: str):
    doc = await db.users.find_one({"id": agent_id})
    if not doc:
        raise HTTPException(404, "Not found")
    return clean(doc)

@api_router.post("/admin/agents")
async def create_agent(payload: AgentIn, user: dict = Depends(require_admin)):
    if await db.users.find_one({"email": payload.email.lower()}):
        raise HTTPException(400, "Email already used")
    doc = {
        "id": str(uuid.uuid4()),
        "email": payload.email.lower(),
        "password_hash": hash_password(payload.password),
        "name": payload.name,
        "role": "agent",
        "phone": payload.phone,
        "photo_url": payload.photo_url,
        "bio": payload.bio,
        "languages": payload.languages or [],
        "specializations": payload.specializations or [],
        "active": True,
        "created_at": now_iso(),
    }
    await db.users.insert_one(doc)
    return clean(doc)


@api_router.get("/admin/agents")
async def admin_list_agents(user: dict = Depends(require_admin)):
    items = [clean(x) async for x in db.users.find({"role": {"$in": ["agent", "admin"]}}).sort("name", 1)]
    return {"total": len(items), "items": items}


@api_router.put("/admin/agents/{agent_id}")
async def admin_update_agent(agent_id: str, payload: AgentUpdate, request: Request, user: dict = Depends(require_admin)):
    existing = await db.users.find_one({"id": agent_id})
    if not existing:
        raise HTTPException(404, "Agent not found")
    upd = payload.model_dump(exclude_unset=True)
    # Prevent lockout: the caller cannot demote themselves or set self.active=false
    if agent_id == user["id"]:
        upd.pop("role", None)
        upd.pop("active", None)
    password_was_changed = False
    if "password" in upd and upd["password"]:
        upd["password_hash"] = hash_password(upd.pop("password"))
        password_was_changed = True
    else:
        upd.pop("password", None)
    if "email" in upd and upd["email"]:
        upd["email"] = upd["email"].lower()
        # enforce email uniqueness
        clash = await db.users.find_one({"email": upd["email"], "id": {"$ne": agent_id}})
        if clash:
            raise HTTPException(400, "Email already used by another user")
    if not upd:
        raise HTTPException(400, "No fields to update")
    upd["updated_at"] = now_iso()
    await db.users.update_one({"id": agent_id}, {"$set": upd})
    updated = await db.users.find_one({"id": agent_id})
    if password_was_changed:
        await _notify_admin_password_changed(
            user=updated, source="admin dashboard (PUT /admin/agents)",
            request=request, actor_email=user.get("email"),
        )
    return clean(updated)


@api_router.delete("/admin/agents/{agent_id}")
async def admin_delete_agent(agent_id: str, user: dict = Depends(require_admin)):
    if agent_id == user["id"]:
        raise HTTPException(400, "You cannot delete your own account")
    target = await db.users.find_one({"id": agent_id})
    if not target:
        raise HTTPException(404, "Agent not found")
    # Guard: never delete the last admin
    if target.get("role") == "admin":
        remaining_admins = await db.users.count_documents({"role": "admin", "id": {"$ne": agent_id}})
        if remaining_admins == 0:
            raise HTTPException(400, "Cannot delete the last admin")
    await db.users.delete_one({"id": agent_id})
    return {"ok": True}


@api_router.post("/admin/agents/{agent_id}/photo")
async def admin_upload_agent_photo(agent_id: str, file: UploadFile = File(...),
                                    user: dict = Depends(require_admin)):
    """Upload a headshot for an agent — same pattern as developer logos."""
    target = await db.users.find_one({"id": agent_id})
    if not target:
        raise HTTPException(404, "Agent not found")
    ext = (file.filename or "").split(".")[-1].lower() or "jpg"
    if ext not in ("png", "jpg", "jpeg", "webp"):
        raise HTTPException(400, "Only PNG, JPG or WEBP headshots are allowed")
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    path = f"agent-photos/{agent_id}-{uuid.uuid4().hex[:8]}.{ext}"
    content_type = MIME_TYPES.get(ext, file.content_type or "application/octet-stream")
    result = put_object(path, data, content_type)
    await db.files.insert_one({
        "id": str(uuid.uuid4()),
        "storage_path": result["path"],
        "original_filename": file.filename,
        "content_type": content_type,
        "size": result.get("size", len(data)),
        "uploaded_by": user["id"],
        "is_deleted": False,
        "created_at": now_iso(),
    })
    photo_url = f"/api/files/{result['path']}"
    await db.users.update_one({"id": agent_id}, {"$set": {"photo_url": photo_url, "updated_at": now_iso()}})
    return {"ok": True, "photo_url": photo_url}

# ==========================================================================
# Uploads
# ==========================================================================
@api_router.post("/upload")
async def upload(file: UploadFile = File(...), user: dict = Depends(require_staff)):
    ext = (file.filename or "").split(".")[-1].lower() if "." in (file.filename or "") else "bin"
    path = f"{APP_NAME}/uploads/{user['id']}/{uuid.uuid4()}.{ext}"
    data = await file.read()
    content_type = MIME_TYPES.get(ext, file.content_type or "application/octet-stream")
    result = put_object(path, data, content_type)
    await db.files.insert_one({
        "id": str(uuid.uuid4()),
        "storage_path": result["path"],
        "original_filename": file.filename,
        "content_type": content_type,
        "size": result.get("size", len(data)),
        "uploaded_by": user["id"],
        "is_deleted": False,
        "created_at": now_iso(),
    })
    return {"path": result["path"], "url": f"/api/files/{result['path']}"}

@api_router.get("/files/{path:path}")
async def download(path: str):
    record = await db.files.find_one({"storage_path": path, "is_deleted": False})
    data, content_type = get_object(path)
    return Response(
        content=data,
        media_type=(record or {}).get("content_type") or content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )

# ==========================================================================
# Calculators
# ==========================================================================
@api_router.post("/calc/mortgage")
async def calc_mortgage(payload: dict):
    price = float(payload.get("price", 0))
    down_pct = float(payload.get("down_payment_percent", 20)) / 100
    rate = float(payload.get("interest_rate", 4.5)) / 100 / 12
    years = int(payload.get("years", 25))
    n = years * 12
    principal = price * (1 - down_pct)
    if rate == 0:
        monthly = principal / n if n else 0
    else:
        monthly = principal * (rate * (1 + rate) ** n) / ((1 + rate) ** n - 1)
    total_paid = monthly * n
    return {
        "monthly_payment": round(monthly, 2),
        "principal": round(principal, 2),
        "down_payment": round(price * down_pct, 2),
        "total_interest": round(total_paid - principal, 2),
        "total_paid": round(total_paid, 2),
    }

@api_router.post("/calc/dld")
async def calc_dld(payload: dict):
    price = float(payload.get("price", 0))
    dld_transfer = price * 0.04
    admin_fee = 4000 if price > 500000 else 2000
    trustee = 4200
    agency_pct = float(payload.get("agency_percent", 2)) / 100
    agency_fee = price * agency_pct
    total = dld_transfer + admin_fee + trustee + agency_fee
    return {
        "dld_transfer_fee": round(dld_transfer, 2),
        "admin_fee": admin_fee,
        "trustee_fee": trustee,
        "agency_fee": round(agency_fee, 2),
        "total_upfront_fees": round(total, 2),
    }

@api_router.post("/calc/roi")
async def calc_roi(payload: dict):
    price = float(payload.get("price", 0))
    annual_rent = float(payload.get("annual_rent", 0))
    service_charges = float(payload.get("service_charges", 0))
    net_yield = ((annual_rent - service_charges) / price) * 100 if price else 0
    gross_yield = (annual_rent / price) * 100 if price else 0
    return {
        "gross_yield_percent": round(gross_yield, 2),
        "net_yield_percent": round(net_yield, 2),
        "net_annual_income": round(annual_rent - service_charges, 2),
    }

@api_router.post("/calc/golden-visa")
async def calc_golden_visa(payload: dict):
    price = float(payload.get("property_value", 0))
    return {
        "eligible_2_year": price >= 750000,
        "eligible_10_year": price >= 2000000,
        "notes": "Property must be complete and mortgage-free portion should meet the threshold. Consult Point Penta advisors for personalised guidance.",
    }

@api_router.post("/calc/currency")
async def calc_currency(payload: dict):
    """AED vs INR appreciation calculator.
    Assumes historical average AED/INR appreciation of ~2.8% per year (2015-2025).
    """
    aed_price = float(payload.get("aed_price", 0))
    aed_inr = float(payload.get("aed_inr_rate", 22.60))
    years = int(payload.get("years", 5))
    appreciation = float(payload.get("annual_appreciation", 2.8)) / 100
    inr_today = aed_price * aed_inr
    inr_future_rate = aed_inr * ((1 + appreciation) ** years)
    inr_future = aed_price * inr_future_rate
    gain = inr_future - inr_today
    return {
        "inr_today": round(inr_today, 2),
        "inr_future": round(inr_future, 2),
        "aed_inr_future": round(inr_future_rate, 4),
        "currency_gain_inr": round(gain, 2),
        "years": years,
    }

@api_router.post("/calc/pre-qualification")
async def calc_prequal(payload: dict):
    """Save a pre-qualification lead and return preliminary eligibility."""
    monthly_income = float(payload.get("monthly_income", 0))
    monthly_debts = float(payload.get("monthly_debts", 0))
    down_payment = float(payload.get("down_payment", 0))
    rate = 4.5 / 100 / 12
    term_months = 25 * 12
    # UAE typically caps mortgage EMI + debts at 50% of income (DBR rule)
    max_emi = max(0, (monthly_income * 0.5) - monthly_debts)
    if rate == 0 or max_emi == 0:
        principal = 0
    else:
        principal = max_emi * ((1 + rate) ** term_months - 1) / (rate * (1 + rate) ** term_months)
    max_property = principal + down_payment
    lead_data = payload.get("lead") or {}
    if lead_data.get("email"):
        lead_doc = {
            "id": str(uuid.uuid4()),
            "stage": "new",
            "source": "pre-qualification",
            "interest": "buy",
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "name": lead_data.get("name", ""),
            "email": lead_data.get("email", ""),
            "phone": lead_data.get("phone", ""),
            "message": f"Pre-qual result: max property AED {int(max_property):,}",
            "budget": f"AED {int(max_property):,}",
        }
        await db.leads.insert_one(lead_doc)
        await db.notifications.insert_one({
            "id": str(uuid.uuid4()),
            "type": "pre-qualification",
            "title": f"Pre-qualification from {lead_data.get('name')}",
            "body": f"Estimated affordable range: AED {int(max_property):,}",
            "lead_id": lead_doc["id"],
            "read": False,
            "created_at": now_iso(),
        })
    return {
        "max_emi": round(max_emi, 2),
        "max_loan_principal": round(principal, 2),
        "max_property_value": round(max_property, 2),
        "notes": "Indicative only. Final approval depends on bank underwriting, credit history and property valuation.",
    }

# ==========================================================================
# Notifications & Analytics
# ==========================================================================
@api_router.get("/admin/notifications")
async def list_notifications(user: dict = Depends(require_staff), unread_only: bool = False):
    query: dict = {}
    if unread_only:
        query["read"] = False
    items = [clean(x) async for x in db.notifications.find(query).sort("created_at", -1).limit(50)]
    return {"items": items}

@api_router.post("/admin/notifications/{nid}/read")
async def mark_notif_read(nid: str, user: dict = Depends(require_staff)):
    await db.notifications.update_one({"id": nid}, {"$set": {"read": True}})
    return {"ok": True}

@api_router.get("/admin/analytics")
async def analytics(user: dict = Depends(require_staff)):
    # Property performance
    top_listings_cursor = db.listings.find({"status": "published"}).sort("views", -1).limit(8)
    top_listings = []
    async for x in top_listings_cursor:
        top_listings.append({
            "id": x.get("id"), "title": x.get("title"),
            "community": x.get("community"), "views": x.get("views", 0),
            "price": x.get("price"), "reference": x.get("reference"),
        })
    # Leads breakdown
    stages_pipeline = [{"$group": {"_id": "$stage", "count": {"$sum": 1}}}]
    stages = {row["_id"] or "new": row["count"] async for row in db.leads.aggregate(stages_pipeline)}
    # Community distribution
    comm_pipeline = [
        {"$match": {"status": "published"}},
        {"$group": {"_id": "$community", "count": {"$sum": 1}, "avg_price": {"$avg": "$price"}}},
        {"$sort": {"count": -1}},
    ]
    communities = []
    async for row in db.listings.aggregate(comm_pipeline):
        communities.append({"community": row["_id"], "count": row["count"], "avg_price": round(row.get("avg_price") or 0, 0)})
    # Leads last 14 days
    from collections import defaultdict
    from datetime import date
    buckets = defaultdict(int)
    cursor = db.leads.find({}, {"created_at": 1})
    async for row in cursor:
        try:
            d = row["created_at"][:10]
            buckets[d] += 1
        except Exception:
            pass
    daily = sorted([{"date": k, "count": v} for k, v in buckets.items()], key=lambda r: r["date"])[-14:]
    return {
        "totals": {
            "published_listings": await db.listings.count_documents({"status": "published"}),
            "pending_listings": await db.listings.count_documents({"status": "pending"}),
            "total_leads": await db.leads.count_documents({}),
            "unread_notifications": await db.notifications.count_documents({"read": False}),
        },
        "top_listings": top_listings,
        "lead_stages": stages,
        "communities": communities,
        "daily_leads": daily,
    }

# ==========================================================================
# SEO — sitemap & robots
# ==========================================================================
@api_router.get("/robots.txt")
async def robots():
    frontend = os.environ.get("FRONTEND_URL", "")
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /login\n"
        f"Sitemap: {frontend}/api/sitemap.xml\n"
    )
    return Response(content=content, media_type="text/plain")

@api_router.get("/sitemap.xml")
async def sitemap():
    frontend = os.environ.get("FRONTEND_URL", "").rstrip("/")
    urls = [
        ("/", "1.0"), ("/properties", "0.9"), ("/rent", "0.8"), ("/off-plan", "0.8"),
        ("/commercial", "0.7"), ("/areas", "0.9"), ("/services", "0.7"),
        ("/agents", "0.7"), ("/journal", "0.7"), ("/calculators", "0.7"),
        ("/mortgage-pre-qualification", "0.7"), ("/valuation", "0.7"),
        ("/list-with-us", "0.7"), ("/about", "0.6"), ("/contact", "0.6"),
    ]
    async for lst in db.listings.find({"status": "published"}, {"id": 1, "updated_at": 1}):
        urls.append((f"/properties/{lst['id']}", "0.8"))
    async for a in db.area_guides.find({"published": True}, {"slug": 1}):
        urls.append((f"/areas/{a['slug']}", "0.7"))
    async for j in db.journal.find({"published": True}, {"slug": 1}):
        urls.append((f"/journal/{j['slug']}", "0.6"))
    xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, priority in urls:
        xml_lines.append(
            f"<url><loc>{frontend}{path}</loc><priority>{priority}</priority></url>"
        )
    xml_lines.append("</urlset>")
    return Response(content="\n".join(xml_lines), media_type="application/xml")

# ==========================================================================
# AI Concierge (Claude Sonnet 4.5)
# ==========================================================================
AI_SYSTEM = (
    "You are Penta Concierge, the AI advisor for Point Penta Real Estate LLC, "
    "a boutique Dubai brokerage. Speak with the warmth and precision of a private "
    "banker. Help buyers, investors, landlords and tenants navigate Dubai property. "
    "Give concise, factual answers (max 6 sentences). Recommend Point Penta agents "
    "for viewings, valuations and off-plan launches. If asked about a specific "
    "property, invite the user to browse /properties or contact us. Never invent "
    "listings or prices. Use AED as the default currency."
)

@api_router.post("/ai/chat")
async def ai_chat(payload: ChatIn):
    from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone

    chat_obj = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=payload.session_id,
        system_message=AI_SYSTEM,
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    await db.chat_history.insert_one({
        "session_id": payload.session_id,
        "role": "user",
        "content": payload.message,
        "created_at": now_iso(),
    })

    async def gen():
        full = ""
        async for ev in chat_obj.stream_message(UserMessage(text=payload.message)):
            if isinstance(ev, TextDelta):
                full += ev.content
                yield f"data: {ev.content}\n\n"
            elif isinstance(ev, StreamDone):
                break
        await db.chat_history.insert_one({
            "session_id": payload.session_id,
            "role": "assistant",
            "content": full,
            "created_at": now_iso(),
        })
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

@api_router.post("/ai/describe-listing")
async def ai_describe(payload: AIDescribeIn, user: dict = Depends(require_staff)):
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    prompt = (
        "Write a premium property listing description for Point Penta Real Estate. "
        "Length ~120 words. Editorial tone, sensory language, no cliches. "
        "Emphasise architecture, view, and lifestyle. End with a call-to-arrange-viewing.\n\n"
        f"Property details: {payload.listing}"
    )
    chat_obj = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"describe-{uuid.uuid4()}",
        system_message="You are a luxury real estate copywriter for Point Penta Dubai.",
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    try:
        result = await chat_obj.send_message(UserMessage(text=prompt))
        return {"description": result}
    except Exception as e:
        logger.error(f"AI describe failed: {e}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable — please retry in a moment.")

# ==========================================================================
# Public stats
# ==========================================================================
@api_router.get("/stats/public")
async def public_stats():
    total_listings = await db.listings.count_documents({"status": "published"})
    total_communities = len(await db.listings.distinct("community", {"status": "published"}))
    total_agents = await db.users.count_documents({"role": "agent"})
    return {
        "listings": total_listings,
        "communities": total_communities,
        "agents": total_agents,
        "years": 12,
    }

@api_router.get("/")
async def root():
    return {"service": "Point Penta Real Estate API", "ok": True}

# ==========================================================================
# Developers
# ==========================================================================
@api_router.get("/developers")
async def list_developers(emirate: Optional[str] = None):
    query: dict = {"$or": [{"published": True}, {"publish_status": "published"}]}
    if emirate:
        query["$and"] = [{"$or": [{"emirate": emirate}, {"emirates_of_operation": emirate}]}]
    items = [clean(x) async for x in db.developers.find(query).sort("name", 1)]
    return {"items": items}

@api_router.get("/developers/{slug}")
async def get_developer(slug: str):
    doc = await db.developers.find_one({"slug": slug})
    if not doc:
        raise HTTPException(404, "Developer not found")
    # Attach related projects and listings
    dev = clean(doc)
    dev["projects"] = [clean(p) async for p in db.projects.find({"developer_id": dev["id"], "published": True})]
    dev["listings"] = [clean(lst) async for lst in db.listings.find({"developer_id": dev["id"], "status": "published"}).limit(12)]
    return dev


# ==========================================================================
# Admin — Developers CRUD (logo upload, edit metadata, publish)
# ==========================================================================
class DeveloperIn(BaseModel):
    slug: str
    name: str
    emirate: Optional[str] = "Dubai"
    emirates_of_operation: List[str] = []
    headquarters: Optional[str] = None
    year_established: Optional[int] = None
    website: Optional[str] = None
    description: Optional[str] = None
    logo: Optional[str] = None
    hero_image: Optional[str] = None
    cover_image: Optional[str] = None
    awards: List[str] = []
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    publish_status: str = "published"
    featured_communities: List[str] = []


class DeveloperUpdate(BaseModel):
    """All fields optional — PUT uses PATCH-like semantics so partial payloads
    (e.g. tests, API consumers) don't wipe existing fields."""
    slug: Optional[str] = None
    name: Optional[str] = None
    emirate: Optional[str] = None
    emirates_of_operation: Optional[List[str]] = None
    headquarters: Optional[str] = None
    year_established: Optional[int] = None
    website: Optional[str] = None
    description: Optional[str] = None
    logo: Optional[str] = None
    hero_image: Optional[str] = None
    cover_image: Optional[str] = None
    awards: Optional[List[str]] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    publish_status: Optional[str] = None
    featured_communities: Optional[List[str]] = None


@api_router.get("/admin/developers")
async def admin_list_developers(user: dict = Depends(require_admin)):
    items = [clean(x) async for x in db.developers.find().sort("name", 1)]
    return {"total": len(items), "items": items}


@api_router.post("/admin/developers")
async def admin_create_developer(payload: DeveloperIn, user: dict = Depends(require_admin)):
    if await db.developers.find_one({"slug": payload.slug}):
        raise HTTPException(400, "Developer slug already exists")
    doc = {
        "id": str(uuid.uuid4()),
        "created_at": now_iso(),
        "created_by": user["id"],
        "published": payload.publish_status == "published",
        **payload.model_dump(),
    }
    await db.developers.insert_one(doc)
    return clean(doc)


@api_router.put("/admin/developers/{slug}")
async def admin_update_developer(slug: str, payload: DeveloperUpdate, user: dict = Depends(require_admin)):
    upd = payload.model_dump(exclude_unset=True)
    if not upd:
        raise HTTPException(400, "No fields to update")
    if "publish_status" in upd:
        upd["published"] = upd["publish_status"] == "published"
    upd["updated_at"] = now_iso()
    r = await db.developers.update_one({"slug": slug}, {"$set": upd})
    if r.matched_count == 0:
        raise HTTPException(404, "Developer not found")
    return clean(await db.developers.find_one({"slug": slug}))


@api_router.delete("/admin/developers/{slug}")
async def admin_delete_developer(slug: str, user: dict = Depends(require_admin)):
    r = await db.developers.delete_one({"slug": slug})
    if r.deleted_count == 0:
        raise HTTPException(404, "Developer not found")
    return {"ok": True}


@api_router.post("/admin/developers/{slug}/logo")
async def admin_upload_developer_logo(slug: str, file: UploadFile = File(...),
                                       user: dict = Depends(require_admin)):
    """Upload a real brand logo for a developer. Stored via the shared object
    store and the resulting URL is written to developers.logo."""
    dev = await db.developers.find_one({"slug": slug})
    if not dev:
        raise HTTPException(404, "Developer not found")
    ext = (file.filename or "").split(".")[-1].lower() or "png"
    if ext not in ("png", "jpg", "jpeg", "webp", "svg"):
        raise HTTPException(400, "Only PNG, JPG, WEBP or SVG logos are allowed")
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    path = f"developer-logos/{slug}-{uuid.uuid4().hex[:8]}.{ext}"
    content_type = MIME_TYPES.get(ext, file.content_type or "application/octet-stream")
    result = put_object(path, data, content_type)
    await db.files.insert_one({
        "id": str(uuid.uuid4()),
        "storage_path": result["path"],
        "original_filename": file.filename,
        "content_type": content_type,
        "size": result.get("size", len(data)),
        "uploaded_by": user["id"],
        "is_deleted": False,
        "created_at": now_iso(),
    })
    logo_url = f"/api/files/{result['path']}"
    await db.developers.update_one({"slug": slug}, {"$set": {"logo": logo_url, "updated_at": now_iso()}})
    return {"ok": True, "logo": logo_url}

# ==========================================================================
# Projects
# ==========================================================================
@api_router.get("/projects")
async def list_projects(status: Optional[str] = None, developer_id: Optional[str] = None, featured: Optional[bool] = None, lang: Optional[str] = None):
    query: dict = {"published": True}
    if status:
        query["status"] = status
    if developer_id:
        query["developer_id"] = developer_id
    if featured is not None:
        query["featured"] = featured
    _al = await _allowed_langs()
    items = [clean(_apply_translation(x, lang, "project", _al)) async for x in db.projects.find(query).sort("featured", -1)]
    return {"items": items}

@api_router.get("/projects/{slug}")
async def get_project(slug: str, lang: Optional[str] = None):
    doc = await db.projects.find_one({"slug": slug})
    if not doc:
        raise HTTPException(404, "Project not found")
    _al = await _allowed_langs()
    proj = clean(_apply_translation(doc, lang, "project", _al))
    if proj.get("developer_id"):
        dev = await db.developers.find_one({"id": proj["developer_id"]})
        proj["developer"] = clean(dev) if dev else None
    proj["listings"] = [clean(_apply_translation(lst, lang, "listing", _al)) async for lst in db.listings.find({"project_id": proj["id"], "status": "published", "visibility": {"$ne": "admin_only"}, "listing_type": {"$ne": "rent"}})]
    return proj

# ==========================================================================
# Testimonials
# ==========================================================================
@api_router.get("/testimonials")
async def list_testimonials(limit: int = 20):
    items = [clean(x) async for x in db.testimonials.find({"published": True}).sort("created_at", -1).limit(limit)]
    return {"items": items}

# ==========================================================================
# FAQs
# ==========================================================================
@api_router.get("/faqs")
async def list_faqs(category: Optional[str] = None):
    query: dict = {}
    if category:
        query["category"] = category
    items = [clean(x) async for x in db.faqs.find(query).sort("position", 1)]
    return {"items": items}

# ==========================================================================
# Communities (rich UAE communities database)
# ==========================================================================
def _community_summary(doc: dict) -> dict:
    """Return safe shape for public map pins."""
    return {
        "id": doc.get("id"), "slug": doc.get("slug"), "name": doc.get("name"),
        "emirate": doc.get("emirate", "Dubai"), "city": doc.get("city", "Dubai"),
        "sub_community": doc.get("sub_community"),
        "hero_image": doc.get("hero_image"),
        "latitude": doc.get("latitude"), "longitude": doc.get("longitude"),
        "average_price_apartment": doc.get("average_price_apartment"),
        "rental_yield": doc.get("rental_yield"),
        "investment_score": doc.get("investment_score"),
    }

@api_router.get("/communities")
async def list_communities(
    emirate: Optional[str] = None,
    city: Optional[str] = None,
    q: Optional[str] = None,
    featured: Optional[bool] = None,
    limit: Optional[int] = None,
    admin_view: bool = False,
    user_role: Optional[str] = None,
    lang: Optional[str] = None,
):
    query: dict = {}
    if not admin_view:
        query["$or"] = [{"publish_status": "published"}, {"published": True}]
    if emirate:
        query["emirate"] = emirate
    if city:
        query["city"] = city
    if featured is not None:
        query["featured"] = featured
    if q:
        query["$and"] = [{"$or": [
            {"name": {"$regex": q, "$options": "i"}},
            {"sub_community": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
        ]}]
    cursor = db.area_guides.find(query).sort([("featured", -1), ("name", 1)])
    if limit:
        cursor = cursor.limit(limit)
    items = [clean(_apply_translation(x, lang, "community", await _allowed_langs())) async for x in cursor]
    return {"items": items}

@api_router.get("/communities/{slug}")
async def get_community(slug: str, lang: Optional[str] = None):
    doc = await db.area_guides.find_one({"slug": slug})
    if not doc:
        raise HTTPException(404, "Community not found")
    _al = await _allowed_langs()
    community = clean(_apply_translation(doc, lang, "community", _al))
    # All published projects in this community (by community name OR community_slug)
    all_projects = [clean(_apply_translation(p, lang, "project", _al)) async for p in db.projects.find({
        "$and": [
            {"$or": [{"community": community.get("name")}, {"community_slug": slug}]},
            {"$or": [{"publish_status": "published"}, {"published": True}]},
        ],
    }).limit(60)]
    community["projects"] = all_projects
    community["off_plan_projects"] = [p for p in all_projects if p.get("status") in ("off-plan", "under-construction")]
    community["ready_projects"] = [p for p in all_projects if p.get("status") in ("ready", "completed")]
    # Distinct developers active in this community
    dev_ids = {p.get("developer_id") for p in all_projects if p.get("developer_id")}
    developers: list = []
    for did in dev_ids:
        dev = await db.developers.find_one({"id": did})
        if dev:
            developers.append(clean(dev))
    community["developers"] = developers
    # Public sales listings only (rentals are admin-only)
    community["listings"] = [clean(_apply_translation(item, lang, "listing", _al)) async for item in db.listings.find({
        "community": {"$regex": f"^{community.get('name','')}$", "$options": "i"},
        "status": "published",
        "visibility": {"$ne": "admin_only"},
        "listing_type": {"$ne": "rent"},
    }).limit(12)]
    # Related agents (explicitly linked in community.related_agent_ids)
    agent_ids = community.get("related_agent_ids") or []
    community["agents"] = []
    if agent_ids:
        async for a in db.users.find({"id": {"$in": agent_ids}}):
            community["agents"].append(clean(a))
    # Related blogs (explicitly linked)
    blog_slugs = community.get("related_blog_slugs") or []
    community["related_blogs"] = []
    if blog_slugs:
        async for b in db.journal.find({"slug": {"$in": blog_slugs}, "published": True}):
            community["related_blogs"].append(clean(_apply_translation(b, lang, "journal", _al)))
    return community

@api_router.post("/admin/communities")
async def create_community(payload: CommunityIn, user: dict = Depends(require_admin)):
    if await db.area_guides.find_one({"slug": payload.slug}):
        raise HTTPException(400, "Community slug already exists")
    doc = {
        "id": str(uuid.uuid4()),
        "created_at": now_iso(),
        "created_by": user["id"],
        "published": payload.publish_status == "published",
        **payload.model_dump(),
    }
    await db.area_guides.insert_one(doc)
    return clean(doc)

@api_router.put("/admin/communities/{slug}")
async def update_community(slug: str, payload: CommunityIn, user: dict = Depends(require_admin)):
    upd = payload.model_dump()
    upd["published"] = payload.publish_status == "published"
    upd["updated_at"] = now_iso()
    result = await db.area_guides.update_one({"slug": slug}, {"$set": upd})
    if result.matched_count == 0:
        raise HTTPException(404, "Community not found")
    return clean(await db.area_guides.find_one({"slug": slug}))

@api_router.delete("/admin/communities/{slug}")
async def delete_community(slug: str, user: dict = Depends(require_admin)):
    r = await db.area_guides.delete_one({"slug": slug})
    if r.deleted_count == 0:
        raise HTTPException(404, "Community not found")
    return {"ok": True}

# ==========================================================================
# Projects — admin CRUD
# ==========================================================================
async def _auto_fill_project_coords(data: dict) -> dict:
    """If a project is created/updated without lat/lng, look up the matching
    community in area_guides and copy its centroid so the project shows on
    /map immediately without manual coordinate entry."""
    if data.get("latitude") and data.get("longitude"):
        return data
    community_name = data.get("community")
    if not community_name:
        return data
    # Case-insensitive exact match on area_guides.name, fallback to slug match
    guide = await db.area_guides.find_one(
        {"name": {"$regex": f"^{community_name}$", "$options": "i"}},
        {"latitude": 1, "longitude": 1},
    )
    if not guide:
        guide = await db.area_guides.find_one(
            {"slug": community_name.lower().replace(" ", "-")},
            {"latitude": 1, "longitude": 1},
        )
    if guide and guide.get("latitude") and guide.get("longitude"):
        # Small deterministic jitter so multiple projects in the same community
        # don't stack exactly on top of one another on the map. Not security-
        # sensitive — SHA-256 used purely as a stable hash for pin placement.
        import hashlib
        salt = int(hashlib.sha256((data.get("slug") or data.get("name") or "").encode()).hexdigest()[:6], 16)
        jitter_lat = ((salt % 100) - 50) * 0.00005
        jitter_lng = (((salt // 100) % 100) - 50) * 0.00005
        data["latitude"] = float(guide["latitude"]) + jitter_lat
        data["longitude"] = float(guide["longitude"]) + jitter_lng
    return data


@api_router.post("/admin/projects")
async def admin_create_project(payload: ProjectIn, user: dict = Depends(require_admin)):
    if await db.projects.find_one({"slug": payload.slug}):
        raise HTTPException(400, "Project slug already exists")
    data = payload.model_dump()
    # Auto-resolve developer_id from slug if not provided
    if not data.get("developer_id") and data.get("developer_slug"):
        dev = await db.developers.find_one({"slug": data["developer_slug"]})
        if dev:
            data["developer_id"] = dev["id"]
    # Auto-place on the map: derive lat/lng from the community centroid if
    # the admin didn't provide them explicitly.
    data = await _auto_fill_project_coords(data)
    doc = {
        "id": str(uuid.uuid4()),
        "created_at": now_iso(),
        "created_by": user["id"],
        "published": payload.publish_status == "published",
        **data,
    }
    await db.projects.insert_one(doc)
    return clean(doc)

@api_router.put("/admin/projects/{slug}")
async def admin_update_project(slug: str, payload: ProjectIn, user: dict = Depends(require_admin)):
    upd = payload.model_dump()
    if not upd.get("developer_id") and upd.get("developer_slug"):
        dev = await db.developers.find_one({"slug": upd["developer_slug"]})
        if dev:
            upd["developer_id"] = dev["id"]
    upd = await _auto_fill_project_coords(upd)
    upd["published"] = payload.publish_status == "published"
    upd["updated_at"] = now_iso()
    r = await db.projects.update_one({"slug": slug}, {"$set": upd})
    if r.matched_count == 0:
        raise HTTPException(404, "Project not found")
    return clean(await db.projects.find_one({"slug": slug}))

@api_router.delete("/admin/projects/{slug}")
async def admin_delete_project(slug: str, user: dict = Depends(require_admin)):
    r = await db.projects.delete_one({"slug": slug})
    if r.deleted_count == 0:
        raise HTTPException(404, "Project not found")
    return {"ok": True}

@api_router.get("/admin/projects")
async def admin_list_projects(publish_status: Optional[str] = None, user: dict = Depends(require_admin)):
    query: dict = {}
    if publish_status:
        query["publish_status"] = publish_status
    items = [clean(x) async for x in db.projects.find(query).sort("created_at", -1)]
    return {"items": items}

# ==========================================================================
# Approvals workflow — drafts / review / publish
# ==========================================================================
@api_router.get("/admin/drafts")
async def admin_drafts(type: Optional[str] = None, user: dict = Depends(require_admin)):
    """List draft/review items across projects & communities."""
    out = {"projects": [], "communities": []}
    q = {"publish_status": {"$in": ["draft", "review"]}}
    if type in (None, "project"):
        out["projects"] = [clean(x) async for x in db.projects.find(q)]
    if type in (None, "community"):
        out["communities"] = [clean(x) async for x in db.area_guides.find(q)]
    return out

@api_router.post("/admin/approve/{doc_type}/{doc_id}")
async def admin_approve(doc_type: str, doc_id: str, action: str = "publish", user: dict = Depends(require_admin)):
    """action = publish | reject | review"""
    if action not in ("publish", "reject", "review"):
        raise HTTPException(400, "Invalid action")
    coll = {"project": db.projects, "community": db.area_guides}.get(doc_type)
    if coll is None:
        raise HTTPException(400, "Invalid doc_type")
    status_map = {"publish": "published", "reject": "draft", "review": "review"}
    new_status = status_map[action]
    r = await coll.update_one(
        {"id": doc_id},
        {"$set": {
            "publish_status": new_status,
            "published": new_status == "published",
            "reviewed_by": user["id"],
            "reviewed_at": now_iso(),
        }},
    )
    if r.matched_count == 0:
        raise HTTPException(404, "Not found")
    return {"ok": True, "publish_status": new_status}

# ==========================================================================
# Data import system — CSV / Excel / JSON / XML / Google Sheets / API
# ==========================================================================
# Column-name aliases → canonical field
FIELD_ALIASES = {
    "project": {
        "name": ["name", "project_name", "title"],
        "slug": ["slug"],
        "developer_slug": ["developer_slug", "developer", "builder"],
        "community": ["community", "area", "location"],
        "sub_community": ["sub_community", "subcommunity"],
        "status": ["status"],
        "handover": ["handover", "handover_date", "completion", "completion_date"],
        "starting_price": ["starting_price", "price_from", "price", "min_price"],
        "unit_mix": ["unit_mix", "units"],
        "unit_types": ["unit_types"],
        "payment_plan": ["payment_plan", "payment"],
        "description": ["description", "about", "summary"],
        "hero_image": ["hero_image", "image", "cover"],
        "latitude": ["latitude", "lat"],
        "longitude": ["longitude", "lng", "lon", "long"],
        "amenities": ["amenities"],
        "brochure_url": ["brochure_url", "brochure"],
        "floor_plans": ["floor_plans", "floorplans"],
    },
    "community": {
        "name": ["name", "community_name"],
        "slug": ["slug"],
        "emirate": ["emirate"],
        "city": ["city"],
        "sub_community": ["sub_community", "subcommunity"],
        "description": ["description", "about"],
        "lifestyle": ["lifestyle"],
        "average_price_apartment": ["average_price_apartment", "avg_price_apt", "avg_apt_price"],
        "average_price_villa": ["average_price_villa", "avg_price_villa"],
        "rental_yield": ["rental_yield", "yield"],
        "investment_score": ["investment_score"],
        "family_score": ["family_score"],
        "luxury_score": ["luxury_score"],
        "latitude": ["latitude", "lat"],
        "longitude": ["longitude", "lng", "lon"],
        "schools": ["schools"],
        "hospitals": ["hospitals"],
        "metro_access": ["metro_access", "metro"],
        "malls": ["malls"],
        "landmarks": ["landmarks"],
        "hero_image": ["hero_image", "image", "cover"],
    },
}

LIST_FIELDS = {"amenities", "schools", "hospitals", "metro_access", "bus_access", "malls",
               "landmarks", "unit_types", "gallery", "floor_plans", "nearby_landmarks"}
NUMBER_FIELDS = {"starting_price", "latitude", "longitude", "average_price_apartment",
                 "average_price_villa", "average_rent_apartment", "rental_yield",
                 "investment_score", "family_score", "luxury_score"}


def _slugify(text: str) -> str:
    import re
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or f"item-{uuid.uuid4().hex[:6]}"


def _normalise_row(row: dict, entity: str) -> dict:
    """Map raw row → canonical field names, coercing types."""
    aliases = FIELD_ALIASES[entity]
    normalised: dict = {}
    lower_row = {(k or "").strip().lower(): v for k, v in row.items()}
    for canonical, keys in aliases.items():
        for k in keys:
            if k in lower_row and lower_row[k] not in (None, ""):
                val = lower_row[k]
                if canonical in LIST_FIELDS:
                    if isinstance(val, str):
                        val = [v.strip() for v in val.split(",") if v.strip()]
                    elif not isinstance(val, list):
                        val = [str(val)]
                elif canonical in NUMBER_FIELDS:
                    try:
                        val = float(str(val).replace(",", ""))
                    except (ValueError, TypeError):
                        continue
                normalised[canonical] = val
                break
    if not normalised.get("slug") and normalised.get("name"):
        normalised["slug"] = _slugify(normalised["name"])
    return normalised


async def _persist_import(entity: str, rows: List[dict], source: str, user_id: str) -> dict:
    """Insert as drafts. Returns counts."""
    coll = db.projects if entity == "project" else db.area_guides
    created = 0
    skipped = 0
    errors: List[str] = []
    for raw in rows:
        try:
            norm = _normalise_row(raw, entity)
            if not norm.get("name") or not norm.get("slug"):
                skipped += 1
                errors.append(f"Missing name/slug: {raw}")
                continue
            if await coll.find_one({"slug": norm["slug"]}):
                skipped += 1
                continue
            doc = {
                "id": str(uuid.uuid4()),
                "created_at": now_iso(),
                "created_by": user_id,
                "publish_status": "draft",
                "published": False,
                "import_source": source,
                **norm,
            }
            await coll.insert_one(doc)
            created += 1
        except Exception as e:  # keep going
            skipped += 1
            errors.append(str(e))
    return {"created": created, "skipped": skipped, "errors": errors[:10]}


@api_router.post("/admin/import/csv")
async def import_csv(entity: str = Query(..., pattern="^(project|community)$"),
                     file: UploadFile = File(...),
                     user: dict = Depends(require_admin)):
    import csv
    import io
    content = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(content))
    rows = list(reader)
    return await _persist_import(entity, rows, f"csv:{file.filename}", user["id"])


@api_router.post("/admin/import/excel")
async def import_excel(entity: str = Query(..., pattern="^(project|community)$"),
                       file: UploadFile = File(...),
                       user: dict = Depends(require_admin)):
    import openpyxl
    import io
    wb = openpyxl.load_workbook(io.BytesIO(await file.read()), data_only=True)
    ws = wb.active
    headers = [str(c.value or "").strip() for c in next(ws.iter_rows(min_row=1, max_row=1))]
    rows = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not any(v is not None for v in row):
            continue
        rows.append({headers[i]: row[i] for i in range(min(len(headers), len(row)))})
    return await _persist_import(entity, rows, f"excel:{file.filename}", user["id"])


class JsonImportIn(BaseModel):
    entity: str
    rows: List[dict]

@api_router.post("/admin/import/json")
async def import_json(payload: JsonImportIn, user: dict = Depends(require_admin)):
    if payload.entity not in ("project", "community"):
        raise HTTPException(400, "entity must be project or community")
    return await _persist_import(payload.entity, payload.rows, "json:payload", user["id"])


class XmlImportIn(BaseModel):
    entity: str
    xml: str
    record_tag: str = "item"

@api_router.post("/admin/import/xml")
async def import_xml(payload: XmlImportIn, user: dict = Depends(require_admin)):
    if payload.entity not in ("project", "community"):
        raise HTTPException(400, "entity must be project or community")
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(payload.xml)
        rows = []
        for node in root.iter(payload.record_tag):
            row = {child.tag: child.text for child in node}
            rows.append(row)
    except Exception as e:
        raise HTTPException(400, f"Invalid XML: {e}")
    return await _persist_import(payload.entity, rows, "xml:payload", user["id"])


class GSheetImportIn(BaseModel):
    entity: str
    sheet_url: str  # publish-to-web CSV export URL

@api_router.post("/admin/import/gsheet")
async def import_gsheet(payload: GSheetImportIn, user: dict = Depends(require_admin)):
    if payload.entity not in ("project", "community"):
        raise HTTPException(400, "entity must be project or community")
    if "docs.google.com" not in payload.sheet_url:
        raise HTTPException(400, "sheet_url must be a Google Sheets 'Publish to web' CSV URL")
    try:
        r = requests.get(payload.sheet_url, timeout=15)
        r.raise_for_status()
    except Exception as e:
        raise HTTPException(400, f"Failed to fetch sheet: {e}")
    import csv
    import io
    reader = csv.DictReader(io.StringIO(r.text))
    rows = list(reader)
    return await _persist_import(payload.entity, rows, f"gsheet:{payload.sheet_url[:60]}", user["id"])


class ApiFeedImportIn(BaseModel):
    entity: str
    url: str
    auth_header: Optional[str] = None
    json_path: Optional[str] = None  # e.g. "data.items"

@api_router.post("/admin/import/api")
async def import_api(payload: ApiFeedImportIn, user: dict = Depends(require_admin)):
    if payload.entity not in ("project", "community"):
        raise HTTPException(400, "entity must be project or community")
    headers = {"Authorization": payload.auth_header} if payload.auth_header else {}
    try:
        r = requests.get(payload.url, headers=headers, timeout=20)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        raise HTTPException(400, f"API fetch failed: {e}")
    if payload.json_path:
        for part in payload.json_path.split("."):
            data = data.get(part) if isinstance(data, dict) else data
            if data is None:
                raise HTTPException(400, f"json_path key '{part}' not found")
    if not isinstance(data, list):
        raise HTTPException(400, "Resolved data is not a list of records")
    return await _persist_import(payload.entity, data, f"api:{payload.url[:60]}", user["id"])


@api_router.post("/admin/import/alnair")
async def import_alnair(user: dict = Depends(require_admin)):
    """Placeholder for the future Alnair integration. When Point Penta obtains
    official API access, the connection URL & auth token will be read from env
    ALNAIR_API_URL / ALNAIR_API_TOKEN and this endpoint will proxy that feed."""
    api_url = os.environ.get("ALNAIR_API_URL")
    api_token = os.environ.get("ALNAIR_API_TOKEN")
    if not api_url or not api_token:
        raise HTTPException(
            status_code=501,
            detail={
                "status": "not_connected",
                "message": "Alnair integration is not yet connected. This module will activate once Point Penta receives official API credentials from Alnair. Absolutely no scraping is performed.",
                "required_env": ["ALNAIR_API_URL", "ALNAIR_API_TOKEN"],
            },
        )
    try:
        r = requests.get(api_url, headers={"Authorization": f"Bearer {api_token}"}, timeout=20)
        r.raise_for_status()
        rows = r.json().get("projects", [])
    except Exception as e:
        raise HTTPException(400, f"Alnair fetch failed: {e}")
    return await _persist_import("project", rows, "alnair:api", user["id"])


# ==========================================================================
# Interactive Dubai map — pins across projects, communities, listings
# ==========================================================================
@api_router.get("/map/pins")
async def map_pins(
    community: Optional[str] = None,
    developer_id: Optional[str] = None,
    status: Optional[str] = None,
    price_min: Optional[float] = None,
    price_max: Optional[float] = None,
    property_type: Optional[str] = None,
    bedrooms_min: Optional[int] = None,
    include: str = "projects,listings,communities",
):
    include_set = {i.strip() for i in include.split(",")}
    result = {"projects": [], "listings": [], "communities": []}

    if "projects" in include_set:
        pq: dict = {
            "latitude": {"$ne": None},
            "$or": [{"publish_status": "published"}, {"published": True}],
        }
        if community:
            pq["community"] = {"$regex": f"^{community}$", "$options": "i"}
        if developer_id:
            pq["developer_id"] = developer_id
        if status:
            pq["status"] = status
        if price_min is not None or price_max is not None:
            pr: dict = {}
            if price_min is not None:
                pr["$gte"] = price_min
            if price_max is not None:
                pr["$lte"] = price_max
            pq["starting_price"] = pr
        async for p in db.projects.find(pq):
            result["projects"].append({
                "id": p.get("id"), "slug": p.get("slug"), "name": p.get("name"),
                "type": "project",
                "latitude": p.get("latitude"), "longitude": p.get("longitude"),
                "status": p.get("status"), "handover": p.get("handover"),
                "starting_price": p.get("starting_price"), "currency": p.get("currency", "AED"),
                "community": p.get("community"), "hero_image": p.get("hero_image"),
                "developer_id": p.get("developer_id"),
            })

    if "listings" in include_set:
        lq: dict = {"status": "published", "latitude": {"$ne": None}}
        if community:
            lq["community"] = {"$regex": f"^{community}$", "$options": "i"}
        if property_type:
            lq["property_type"] = property_type
        if bedrooms_min is not None:
            lq["bedrooms"] = {"$gte": bedrooms_min}
        if price_min is not None or price_max is not None:
            pr: dict = {}
            if price_min is not None:
                pr["$gte"] = price_min
            if price_max is not None:
                pr["$lte"] = price_max
            lq["price"] = pr
        async for l_ in db.listings.find(lq).limit(500):
            result["listings"].append({
                "id": l_.get("id"), "title": l_.get("title"), "type": "listing",
                "latitude": l_.get("latitude"), "longitude": l_.get("longitude"),
                "price": l_.get("price"), "currency": l_.get("currency", "AED"),
                "bedrooms": l_.get("bedrooms"), "property_type": l_.get("property_type"),
                "community": l_.get("community"),
                "hero_image": (l_.get("images") or [None])[0],
            })

    if "communities" in include_set:
        cq: dict = {
            "latitude": {"$ne": None},
            "$or": [{"publish_status": "published"}, {"published": True}],
        }
        async for c in db.area_guides.find(cq):
            result["communities"].append(_community_summary(c))

    return result

# ==========================================================================
# CRM — Lead activities, email templates, send-email
# ==========================================================================
ACTIVITY_TYPES = {"note", "status", "call", "viewing", "email", "task"}

class LeadActivityIn(BaseModel):
    type: str  # note | status | call | viewing | email | task
    title: Optional[str] = None
    body: Optional[str] = None
    outcome: Optional[str] = None  # e.g. "connected", "no-answer", "voicemail"
    scheduled_at: Optional[str] = None  # ISO string for viewings/tasks
    metadata: Optional[dict] = None


class EmailTemplateIn(BaseModel):
    name: str
    category: str = "general"  # welcome | followup | viewing | pricing | closing | general
    subject: str
    body: str
    variables: List[str] = []


class SendEmailIn(BaseModel):
    template_id: Optional[str] = None
    subject: str
    body: str


@api_router.get("/admin/leads/{lead_id}")
async def admin_lead_detail(lead_id: str, user: dict = Depends(require_staff)):
    lead = await db.leads.find_one({"id": lead_id})
    if not lead:
        raise HTTPException(404, "Lead not found")
    activities = [clean(a) async for a in
                  db.lead_activities.find({"lead_id": lead_id}).sort("created_at", -1)]
    return {"lead": clean(lead), "activities": activities}


@api_router.post("/admin/leads/{lead_id}/activities")
async def admin_add_activity(lead_id: str, payload: LeadActivityIn, user: dict = Depends(require_staff)):
    if payload.type not in ACTIVITY_TYPES:
        raise HTTPException(400, f"type must be one of {sorted(ACTIVITY_TYPES)}")
    lead = await db.leads.find_one({"id": lead_id})
    if not lead:
        raise HTTPException(404, "Lead not found")
    doc = {
        "id": str(uuid.uuid4()),
        "lead_id": lead_id,
        "author_id": user["id"],
        "author_name": user.get("name") or user.get("email"),
        "created_at": now_iso(),
        **payload.model_dump(),
    }
    await db.lead_activities.insert_one(doc)
    # Update lead updated_at + latest_activity for list views
    await db.leads.update_one(
        {"id": lead_id},
        {"$set": {"updated_at": now_iso(),
                  "latest_activity_type": payload.type,
                  "latest_activity_at": now_iso()}},
    )
    return clean(doc)


@api_router.delete("/admin/leads/{lead_id}/activities/{activity_id}")
async def admin_delete_activity(lead_id: str, activity_id: str, user: dict = Depends(require_staff)):
    r = await db.lead_activities.delete_one({"id": activity_id, "lead_id": lead_id})
    if r.deleted_count == 0:
        raise HTTPException(404, "Activity not found")
    return {"ok": True}


@api_router.get("/admin/email-templates")
async def admin_list_email_templates(user: dict = Depends(require_staff)):
    items = [clean(t) async for t in db.email_templates.find().sort("category", 1)]
    return {"items": items}


@api_router.post("/admin/email-templates")
async def admin_create_email_template(payload: EmailTemplateIn, user: dict = Depends(require_admin)):
    doc = {
        "id": str(uuid.uuid4()),
        "created_at": now_iso(),
        "created_by": user["id"],
        **payload.model_dump(),
    }
    await db.email_templates.insert_one(doc)
    return clean(doc)


@api_router.put("/admin/email-templates/{template_id}")
async def admin_update_email_template(template_id: str, payload: EmailTemplateIn,
                                      user: dict = Depends(require_admin)):
    r = await db.email_templates.update_one(
        {"id": template_id},
        {"$set": {**payload.model_dump(), "updated_at": now_iso()}},
    )
    if r.matched_count == 0:
        raise HTTPException(404, "Template not found")
    return clean(await db.email_templates.find_one({"id": template_id}))


@api_router.delete("/admin/email-templates/{template_id}")
async def admin_delete_email_template(template_id: str, user: dict = Depends(require_admin)):
    r = await db.email_templates.delete_one({"id": template_id})
    if r.deleted_count == 0:
        raise HTTPException(404, "Template not found")
    return {"ok": True}


def _body_to_html(text: str) -> str:
    """Convert a plain-text email body (with \\n newlines) into inline-safe HTML.
    We wrap the message in a table-based layout with the Point Penta letterhead
    so agent emails look professional in every client (Gmail, Outlook, Apple)."""
    import html
    safe = html.escape(text or "").replace("\n", "<br>")
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" '
        'style="background:#F7F5F0;padding:32px 0;font-family:Georgia,serif;color:#111">'
        '<tr><td align="center">'
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="600" '
        'style="background:#FFFFFF;padding:40px;border:1px solid #E5E7EB">'
        '<tr><td style="border-bottom:1px solid #E5E7EB;padding-bottom:16px;'
        'font-family:Georgia,serif;font-size:20px;letter-spacing:0.02em;color:#0F3D2E">'
        'Point Penta Real Estate'
        '</td></tr>'
        '<tr><td style="padding-top:24px;font-family:Georgia,serif;font-size:15px;'
        f'line-height:1.7;color:#111">{safe}</td></tr>'
        '<tr><td style="border-top:1px solid #E5E7EB;margin-top:24px;padding-top:16px;'
        'font-family:Arial,sans-serif;font-size:12px;color:#6B7280">'
        '902, Ithra Tower, Al Garhoud, Dubai, UAE &middot; '
        '<a href="https://pointpenta.com" style="color:#0F3D2E;text-decoration:none">pointpenta.com</a> &middot; '
        '+971 55 739 6664 &middot; '
        '<a href="mailto:info@pointpenta.com" style="color:#0F3D2E;text-decoration:none">info@pointpenta.com</a>'
        '</td></tr>'
        '</table></td></tr></table>'
    )


async def _dispatch_via_resend(to_email: str, subject: str, html_body: str,
                                text_body: str) -> dict:
    """Send an email via Resend. Runs the sync SDK in a thread pool so we
    don't block the FastAPI event loop. Returns Resend's response dict or
    raises Exception with a readable message."""
    params = {
        "from": RESEND_FROM_EMAIL,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
        "text": text_body,
        "reply_to": RESEND_REPLY_TO,
    }
    return await asyncio.to_thread(resend.Emails.send, params)


async def _notify_admin_password_changed(
    user: dict, source: str, request: Optional[Request] = None,
    actor_email: Optional[str] = None,
) -> None:
    """Send a security-event email to the backup admin mailbox whenever an
    admin account's password changes. Non-blocking best-effort — failures are
    logged, never raised."""
    try:
        if not user or user.get("role") != "admin":
            return
        if not PASSWORD_RESET_BACKUP_EMAIL or not RESEND_API_KEY:
            return
        ip = "unknown"
        ua = "unknown"
        if request is not None:
            ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
                  or (request.client.host if request.client else "unknown"))
            ua = request.headers.get("user-agent", "unknown")
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        subject = f"[Point Penta · Security] Admin password changed — {user.get('email')}"
        text_body = (
            "A Point Penta admin account password has just been changed.\n\n"
            f"Account : {user.get('email')}\n"
            f"Name    : {user.get('name') or '—'}\n"
            f"Source  : {source}\n"
            f"Actor   : {actor_email or 'self / reset-link holder'}\n"
            f"When    : {ts}\n"
            f"IP      : {ip}\n"
            f"Agent   : {ua}\n\n"
            "If you did not perform or authorise this change, revoke the account "
            "immediately from the admin dashboard and request a new reset.\n\n"
            "— Point Penta Real Estate · Security notice"
        )
        html_body = _body_to_html(text_body)
        await _dispatch_via_resend(
            to_email=PASSWORD_RESET_BACKUP_EMAIL,
            subject=subject, html_body=html_body, text_body=text_body,
        )
        logger.info(f"Security notice dispatched to {PASSWORD_RESET_BACKUP_EMAIL} for {user.get('email')}")
    except Exception as e:
        logger.error(f"Security notice dispatch failed: {e}")


def _render_email(text: str, ctx: dict) -> str:
    """Minimal {{var}} interpolation."""
    import re
    return re.sub(r"\{\{\s*([\w.]+)\s*\}\}", lambda m: str(ctx.get(m.group(1), "")), text or "")


@api_router.post("/admin/leads/{lead_id}/send-email")
async def admin_send_email(lead_id: str, payload: SendEmailIn, user: dict = Depends(require_staff)):
    lead = await db.leads.find_one({"id": lead_id})
    if not lead:
        raise HTTPException(404, "Lead not found")
    if not lead.get("email"):
        raise HTTPException(400, "Lead has no email address on file")
    ctx = {
        "name": lead.get("name"), "email": lead.get("email"),
        "phone": lead.get("phone"), "listing_title": lead.get("listing_title", ""),
        "agent_name": user.get("name") or user.get("email"),
    }
    rendered_subject = _render_email(payload.subject, ctx)
    rendered_body = _render_email(payload.body, ctx)
    html_body = _body_to_html(rendered_body)

    provider_response = None
    delivery_error = None
    if RESEND_API_KEY:
        try:
            provider_response = await _dispatch_via_resend(
                to_email=lead["email"],
                subject=rendered_subject,
                html_body=html_body,
                text_body=rendered_body,
            )
            delivery = f"sent via Resend (id={provider_response.get('id', 'unknown')})"
        except Exception as e:  # noqa: BLE001 — surface provider error to activity log
            delivery_error = str(e)
            delivery = f"failed: {delivery_error[:200]}"
            logger.error(f"Resend dispatch failed for lead {lead_id}: {e}")
    else:
        delivery = "queued (no RESEND_API_KEY configured — activity logged only)"

    activity = {
        "id": str(uuid.uuid4()),
        "lead_id": lead_id,
        "author_id": user["id"],
        "author_name": user.get("name") or user.get("email"),
        "created_at": now_iso(),
        "type": "email",
        "title": rendered_subject,
        "body": rendered_body,
        "outcome": delivery,
        "metadata": {
            "template_id": payload.template_id,
            "to": lead.get("email"),
            "from": RESEND_FROM_EMAIL,
            "provider_id": (provider_response or {}).get("id"),
            "error": delivery_error,
        },
    }
    await db.lead_activities.insert_one(activity)
    await db.leads.update_one(
        {"id": lead_id},
        {"$set": {"updated_at": now_iso(),
                  "latest_activity_type": "email",
                  "latest_activity_at": now_iso()}},
    )
    if delivery_error:
        # Still return 200 with error surfaced so the agent can retry / see it
        # in the timeline, but the frontend can also show a toast on `error`.
        return {"ok": False, "delivery": delivery, "error": delivery_error,
                "activity": clean(activity)}
    return {"ok": True, "delivery": delivery, "activity": clean(activity)}


# ==========================================================================
# i18n translation cache (Emergent LLM → per-entity translations)
# ==========================================================================
SUPPORTED_LANGS = {"en", "ar", "ru", "zh", "fr", "ja", "ko"}
LANG_NAMES = {
    "ar": "Arabic (Modern Standard Arabic)",
    "ru": "Russian",
    "zh": "Chinese (Simplified)",
    "fr": "French",
    "ja": "Japanese",
    "ko": "Korean",
}

TRANSLATABLE_FIELDS = {
    "listing": ["title", "description", "tagline"],
    "project": ["name", "description", "tagline", "seo_title", "seo_description"],
    "community": ["name", "tagline", "description", "lifestyle", "intro",
                  "connectivity", "seo_title", "seo_description"],
    "journal": ["title", "excerpt", "body"],
}

_ENTITY_TO_COLLECTION = {
    "listing": "listings",
    "project": "projects",
    "community": "area_guides",
    "journal": "journal",
}


class TranslateOneIn(BaseModel):
    entity: str  # listing | project | community | journal
    doc_id: str
    lang: str


async def _translate_text_batch(texts: List[str], lang: str) -> List[str]:
    """Translate a batch of short strings to `lang` using Emergent LLM (Claude Sonnet)."""
    if not texts:
        return []
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    lang_name = LANG_NAMES.get(lang, lang)
    prompt = (
        f"Translate each of the following real-estate marketing strings to {lang_name}. "
        "Preserve tone (premium, editorial), keep proper nouns (Point Penta, Dubai, community names, "
        "developer names like Emaar/Damac/Sobha/Nakheel) unchanged. "
        "Return ONLY a JSON array of strings in the same order, no other text.\n\n"
        f"Strings:\n{json.dumps(texts, ensure_ascii=False)}"
    )
    chat_obj = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"translate-{uuid.uuid4()}",
        system_message="You are a professional real-estate translator. You return only valid JSON.",
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    resp = await chat_obj.send_message(UserMessage(text=prompt))
    # Try to parse JSON from response
    txt = resp.strip()
    if txt.startswith("```"):
        txt = txt.strip("`").split("\n", 1)[-1]
        if txt.endswith("```"):
            txt = txt.rsplit("```", 1)[0]
    try:
        data = json.loads(txt)
        if isinstance(data, list) and len(data) == len(texts):
            return [str(x) for x in data]
    except (json.JSONDecodeError, ValueError):
        pass
    # Fallback: return originals to avoid destroying content
    return texts


@api_router.post("/admin/translate")
async def admin_translate_one(payload: TranslateOneIn, user: dict = Depends(require_staff)):
    if payload.lang not in SUPPORTED_LANGS or payload.lang == "en":
        raise HTTPException(400, "Unsupported target language")
    if payload.entity not in _ENTITY_TO_COLLECTION:
        raise HTTPException(400, "Unsupported entity")
    coll = getattr(db, _ENTITY_TO_COLLECTION[payload.entity])
    doc = await coll.find_one({"id": payload.doc_id})
    if not doc:
        # try by slug
        doc = await coll.find_one({"slug": payload.doc_id})
    if not doc:
        raise HTTPException(404, "Document not found")

    fields = TRANSLATABLE_FIELDS[payload.entity]
    source_values = [doc.get(f) or "" for f in fields]
    translated = await _translate_text_batch(source_values, payload.lang)
    translations = doc.get("translations") or {}
    lang_block = {f: t for f, t in zip(fields, translated) if t}
    # Machine-generated: always saved as DRAFT — admin must review + publish.
    lang_block["_status"] = "draft"
    lang_block["_source"] = "machine"
    lang_block["_updated_at"] = now_iso()
    translations[payload.lang] = lang_block
    await coll.update_one({"_id": doc["_id"]}, {"$set": {"translations": translations}})
    return {"ok": True, "entity": payload.entity, "lang": payload.lang, "status": "draft", "translations": lang_block}


@api_router.post("/admin/translate/bulk")
async def admin_translate_bulk(entity: str = Query(...),
                               langs: str = Query("ar,ru,zh,fr,ja,ko"),
                               limit: int = Query(50),
                               user: dict = Depends(require_admin)):
    """Translate up to `limit` documents of `entity` into all `langs` (comma-list).
    Skips any (doc, lang) pair that is already translated."""
    if entity not in _ENTITY_TO_COLLECTION:
        raise HTTPException(400, "Unsupported entity")
    lang_list = [x for x in langs.split(",") if x.strip() in SUPPORTED_LANGS and x != "en"]
    coll = getattr(db, _ENTITY_TO_COLLECTION[entity])
    fields = TRANSLATABLE_FIELDS[entity]

    docs = [d async for d in coll.find().limit(limit)]
    processed = 0
    for doc in docs:
        translations = doc.get("translations") or {}
        source_values = [doc.get(f) or "" for f in fields]
        for lang in lang_list:
            existing = translations.get(lang) or {}
            # Skip if fully translated already (any status) — bulk is only for gaps.
            if all(k in existing for k in fields):
                continue
            translated = await _translate_text_batch(source_values, lang)
            block = {f: t for f, t in zip(fields, translated) if t}
            block["_status"] = "draft"
            block["_source"] = "machine"
            block["_updated_at"] = now_iso()
            translations[lang] = block
        await coll.update_one({"_id": doc["_id"]}, {"$set": {"translations": translations}})
        processed += 1
    return {"ok": True, "entity": entity, "processed": processed, "langs": lang_list, "note": "Translations saved as DRAFT — publish each language from the Translations admin page before it appears on the public site."}


# ==========================================================================
# Bulk translate + publish — background job + single-call publish-all
# ==========================================================================
async def _run_bulk_translate_job(job_id: str, target_langs: List[str]) -> None:
    """Background task: iterate every entity × every lang × every doc and
    machine-translate any missing (doc, lang) pair. Progress is persisted to
    db.translation_jobs so the admin UI can poll."""
    try:
        # Count total pending pairs so the UI can render % progress.
        total_pairs = 0
        pair_plan: list[tuple[str, dict]] = []
        for entity, coll_name in _ENTITY_TO_COLLECTION.items():
            coll = getattr(db, coll_name)
            fields = TRANSLATABLE_FIELDS[entity]
            async for doc in coll.find():
                translations = doc.get("translations") or {}
                for lang in target_langs:
                    existing = translations.get(lang) or {}
                    if not all(k in existing for k in fields):
                        pair_plan.append((entity, {"id": str(doc["_id"]), "lang": lang}))
                        total_pairs += 1
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"total_pairs": total_pairs, "started_at": now_iso(), "status": "running"}},
        )
        done = 0
        errors = 0
        for entity, task in pair_plan:
            coll_name = _ENTITY_TO_COLLECTION[entity]
            coll = getattr(db, coll_name)
            fields = TRANSLATABLE_FIELDS[entity]
            from bson import ObjectId
            try:
                doc = await coll.find_one({"_id": ObjectId(task["id"])})
            except Exception:
                doc = None
            if not doc:
                errors += 1
                continue
            translations = doc.get("translations") or {}
            lang = task["lang"]
            existing = translations.get(lang) or {}
            if all(k in existing for k in fields):
                done += 1
                continue
            source_values = [doc.get(f) or "" for f in fields]
            try:
                translated = await _translate_text_batch(source_values, lang)
                block = {f: t for f, t in zip(fields, translated) if t}
                block["_status"] = "draft"
                block["_source"] = "machine"
                block["_updated_at"] = now_iso()
                translations[lang] = block
                await coll.update_one({"_id": doc["_id"]}, {"$set": {"translations": translations}})
            except Exception as e:
                errors += 1
                logger.error(f"bulk-translate: {entity} {task['id']} → {lang} failed: {e}")
            done += 1
            # Persist progress every 5 pairs so the UI feels live.
            if done % 5 == 0 or done == total_pairs:
                await db.translation_jobs.update_one(
                    {"id": job_id},
                    {"$set": {"done_pairs": done, "errors": errors, "last_update": now_iso()}},
                )
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"done_pairs": done, "errors": errors,
                       "status": "completed", "completed_at": now_iso()}},
        )
    except Exception as e:
        logger.exception(f"bulk-translate job {job_id} crashed: {e}")
        await db.translation_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "failed", "error": str(e), "completed_at": now_iso()}},
        )


@api_router.post("/admin/translate/run-all")
async def admin_translate_run_all(langs: str = Query("ar,ru,zh,fr,ja,ko"),
                                   user: dict = Depends(require_admin)):
    """Kick off a background translation job covering every entity × every lang.
    Any missing (doc, lang) pair is filled with machine drafts. Returns job_id
    for polling — the job runs asynchronously, not blocking this request."""
    lang_list = [x.strip() for x in langs.split(",") if x.strip() in SUPPORTED_LANGS and x.strip() != "en"]
    if not lang_list:
        raise HTTPException(400, "No valid target languages")
    # Prevent concurrent jobs.
    running = await db.translation_jobs.find_one({"status": "running"})
    if running:
        return {"ok": False, "detail": "A translation job is already running", "job_id": running["id"]}
    job_id = str(uuid.uuid4())
    await db.translation_jobs.insert_one({
        "id": job_id, "status": "queued", "langs": lang_list,
        "created_at": now_iso(), "created_by": user["id"],
        "total_pairs": 0, "done_pairs": 0, "errors": 0,
    })
    # Fire-and-forget background task.
    asyncio.create_task(_run_bulk_translate_job(job_id, lang_list))
    return {"ok": True, "job_id": job_id, "langs": lang_list, "status": "queued"}


@api_router.get("/admin/translate/job/{job_id}")
async def admin_translate_job_status(job_id: str, user: dict = Depends(require_staff)):
    job = await db.translation_jobs.find_one({"id": job_id}, {"_id": 0})
    if not job:
        raise HTTPException(404, "Job not found")
    total = job.get("total_pairs") or 0
    done = job.get("done_pairs") or 0
    job["percent"] = round(100.0 * done / total, 1) if total > 0 else 0.0
    return job


@api_router.get("/admin/translate/latest-job")
async def admin_translate_latest_job(user: dict = Depends(require_staff)):
    """Return the most recent translation job (any status). Lets any admin
    session hydrate live progress without needing the local job_id."""
    job = await db.translation_jobs.find_one(sort=[("created_at", -1)], projection={"_id": 0})
    if not job:
        return {"job": None}
    total = job.get("total_pairs") or 0
    done = job.get("done_pairs") or 0
    job["percent"] = round(100.0 * done / total, 1) if total > 0 else 0.0
    return {"job": job}


@api_router.post("/admin/i18n/publish-all-drafts")
async def admin_publish_all_drafts(user: dict = Depends(require_admin)):
    """One-shot publish: promote every draft/review translation to published across
    all entities and all languages, AND flip every global-lang status to published.
    Use with care — this bypasses per-doc review."""
    entity_counts: dict = {}
    for entity, coll_name in _ENTITY_TO_COLLECTION.items():
        coll = getattr(db, coll_name)
        published_total = 0
        for lang in SUPPORTED_LANGS:
            if lang == "en":
                continue
            res = await coll.update_many(
                {f"translations.{lang}._status": {"$in": ["draft", "review"]}},
                {"$set": {f"translations.{lang}._status": "published",
                           f"translations.{lang}._published_at": now_iso(),
                           f"translations.{lang}._published_by": user["id"]}},
            )
            published_total += res.modified_count
        entity_counts[entity] = published_total
    # Flip global statuses too — a language only reaches the public site when both
    # the doc AND the global lang are published.
    settings = await db.i18n_settings.find_one({"_id": "global"}) or {"_id": "global", "langs": {}}
    for lang in SUPPORTED_LANGS:
        if lang == "en":
            continue
        settings.setdefault("langs", {})[lang] = "published"
    settings["updated_at"] = now_iso()
    settings["updated_by"] = user["id"]
    await db.i18n_settings.replace_one({"_id": "global"}, settings, upsert=True)
    _invalidate_lang_cache()
    return {"ok": True, "published_per_entity": entity_counts,
             "global_langs_published": [code for code in SUPPORTED_LANGS if code != "en"]}



TRANSLATION_STATUSES = {"not_started", "draft", "review", "published"}

# In-memory cache of allowed langs (10s TTL). Read endpoints call `_allowed_langs()`
# which resolves the global settings quickly. Admin updates invalidate the cache.
_ALLOWED_LANGS_CACHE: dict = {"expires_at": 0, "value": {"en"}}


async def _allowed_langs() -> set:
    import time
    now = time.time()
    if _ALLOWED_LANGS_CACHE["expires_at"] > now:
        return _ALLOWED_LANGS_CACHE["value"]
    doc = await db.i18n_settings.find_one({"_id": "global"})
    stored = (doc or {}).get("langs") or {}
    out = {"en"} | {lang for lang, s in stored.items() if s == "published"}
    _ALLOWED_LANGS_CACHE["value"] = out
    _ALLOWED_LANGS_CACHE["expires_at"] = now + 10
    return out


def _invalidate_lang_cache():
    _ALLOWED_LANGS_CACHE["expires_at"] = 0


async def _get_global_lang_status() -> dict:
    """Return {lang: status} where status is in TRANSLATION_STATUSES.
    English is always 'published'. Other languages default to 'not_started'."""
    doc = await db.i18n_settings.find_one({"_id": "global"})
    stored = (doc or {}).get("langs") or {}
    out = {"en": "published"}
    for lang in SUPPORTED_LANGS:
        if lang == "en":
            continue
        out[lang] = stored.get(lang, "not_started")
    return out


@api_router.get("/i18n/status")
async def public_i18n_status():
    """Which languages are approved for public display? English + any language whose
    global status is 'published'."""
    langs = await _get_global_lang_status()
    enabled = [code for code, status in langs.items() if status == "published"]
    return {"enabled_langs": enabled, "default": "en"}


@api_router.get("/admin/i18n/status")
async def admin_i18n_status(user: dict = Depends(require_staff)):
    """Detailed status for admins — global status + per-entity coverage counts."""
    langs = await _get_global_lang_status()
    coverage: dict = {}
    for entity, coll_name in _ENTITY_TO_COLLECTION.items():
        coll = getattr(db, coll_name)
        total = await coll.count_documents({})
        by_lang = {}
        for lang in SUPPORTED_LANGS:
            if lang == "en":
                continue
            published = await coll.count_documents({f"translations.{lang}._status": "published"})
            draft = await coll.count_documents({f"translations.{lang}._status": {"$in": ["draft", "review"]}})
            by_lang[lang] = {"published": published, "draft_or_review": draft}
        coverage[entity] = {"total": total, "by_lang": by_lang}
    return {"global": langs, "coverage": coverage}


class GlobalLangStatusIn(BaseModel):
    lang: str
    status: str  # not_started | draft | review | published


@api_router.post("/admin/i18n/global-status")
async def admin_set_global_lang_status(payload: GlobalLangStatusIn, user: dict = Depends(require_admin)):
    if payload.lang not in SUPPORTED_LANGS or payload.lang == "en":
        raise HTTPException(400, "Unsupported language (en is always published)")
    if payload.status not in TRANSLATION_STATUSES:
        raise HTTPException(400, f"status must be one of {sorted(TRANSLATION_STATUSES)}")
    doc = await db.i18n_settings.find_one({"_id": "global"}) or {"_id": "global", "langs": {}}
    doc["langs"] = {**doc.get("langs", {}), payload.lang: payload.status}
    doc["updated_at"] = now_iso()
    doc["updated_by"] = user["id"]
    await db.i18n_settings.replace_one({"_id": "global"}, doc, upsert=True)
    _invalidate_lang_cache()
    return {"ok": True, "lang": payload.lang, "status": payload.status}


class EntityLangStatusIn(BaseModel):
    entity: str
    doc_id: str  # id or slug
    lang: str
    status: str  # draft | review | published
    fields: Optional[dict] = None  # optional edited translated fields to persist alongside status


@api_router.post("/admin/i18n/entity-status")
async def admin_set_entity_status(payload: EntityLangStatusIn, user: dict = Depends(require_staff)):
    """Set (or upsert) the per-entity translation status. Optional `fields` payload
    allows the admin to save hand-edited translations before publishing."""
    if payload.entity not in _ENTITY_TO_COLLECTION:
        raise HTTPException(400, "Unsupported entity")
    if payload.lang not in SUPPORTED_LANGS or payload.lang == "en":
        raise HTTPException(400, "Unsupported language")
    if payload.status not in TRANSLATION_STATUSES:
        raise HTTPException(400, "Unsupported status")
    coll = getattr(db, _ENTITY_TO_COLLECTION[payload.entity])
    doc = await coll.find_one({"id": payload.doc_id}) or await coll.find_one({"slug": payload.doc_id})
    if not doc:
        raise HTTPException(404, "Document not found")
    translations = doc.get("translations") or {}
    lang_block = translations.get(payload.lang) or {}
    if payload.fields:
        # allow only known translatable fields
        allowed = set(TRANSLATABLE_FIELDS[payload.entity])
        for k, v in payload.fields.items():
            if k in allowed:
                lang_block[k] = v
    lang_block["_status"] = payload.status
    lang_block["_updated_at"] = now_iso()
    lang_block["_updated_by"] = user["id"]
    translations[payload.lang] = lang_block
    await coll.update_one({"_id": doc["_id"]}, {"$set": {"translations": translations}})
    return {"ok": True, "entity": payload.entity, "lang": payload.lang, "status": payload.status}


def _apply_translation(doc: dict, lang: Optional[str], entity: str, allowed_langs: Optional[set] = None) -> dict:
    """Overlay a translation ONLY if that entity's translation for `lang` is `_status='published'`
    AND `lang` is in the globally-approved allowed_langs set. Otherwise return English as-is.

    This guarantees rule #6/#7/#10:
      - No mixing of English and translated text on the same page.
      - Missing/unpublished translation → English fallback.
      - Only published translations reach the public site.
    """
    if not lang or lang == "en":
        return doc
    # Consult the module-level in-memory cache of globally-approved languages.
    if allowed_langs is None:
        allowed_langs = _ALLOWED_LANGS_CACHE.get("value") or {"en"}
    if lang not in allowed_langs:
        return doc
    tr = (doc.get("translations") or {}).get(lang)
    if not tr:
        return doc
    if tr.get("_status") != "published":
        return doc
    out = {**doc}
    for k, v in tr.items():
        if k.startswith("_"):
            continue
        if v:
            out[k] = v
    return out


# ==========================================================================
# Cron Trigger for Vercel
# ==========================================================================
@api_router.get("/cron/daily-journal")
async def trigger_daily_journal(authorization: Optional[str] = Header(None)):
    cron_secret = os.environ.get("CRON_SECRET")
    if cron_secret and authorization != f"Bearer {cron_secret}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    from journal_ai import generate_and_save_daily_post
    try:
        result = await generate_and_save_daily_post(db, EMERGENT_LLM_KEY)
        return {"status": "success", "result": result}
    except Exception as e:
        logger.error(f"Daily journal job via cron failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================================================
# Register
# ==========================================================================
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

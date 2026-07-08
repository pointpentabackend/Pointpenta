import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "@/lib/api";
import PropertyCard from "@/components/PropertyCard";
import SEO from "@/components/SEO";
import Breadcrumbs from "@/components/Breadcrumbs";
import { MagnifyingGlass, BookmarkSimple, ArrowsDownUp, SlidersHorizontal } from "@phosphor-icons/react";
import { savedSearches, useLocalList, recentlyViewed } from "@/lib/storage";
import { toast } from "sonner";

const MODE_LABELS = {
  buy: { title: "Homes for sale", overline: "Buy", listing_type: "buy" },
  rent: { title: "Rental homes", overline: "Rent", listing_type: "rent" },
  "off-plan": { title: "Off-plan launches", overline: "Off-plan", listing_type: "off-plan" },
  commercial: { title: "Commercial mandates", overline: "Commercial", listing_type: "commercial" },
};

const SORTS = [
  { k: "newest", label: "Newest" },
  { k: "price_asc", label: "Price · low to high" },
  { k: "price_desc", label: "Price · high to low" },
  { k: "beds_desc", label: "Bedrooms · most first" },
  { k: "area_desc", label: "Area · largest first" },
];

const EMIRATES = ["Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Ras Al Khaimah", "Fujairah", "Umm Al Quwain"];
const VIEWS = ["Sea", "Marina", "Burj Khalifa", "Skyline", "Golf", "Park", "Community", "Canal"];
const FURNISHINGS = ["Furnished", "Semi-furnished", "Unfurnished"];

export default function Properties({ mode = "buy" }) {
  const label = MODE_LABELS[mode] || MODE_LABELS.buy;
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [params] = useSearchParams();
  const [community, setCommunity] = useState(params.get("community") || "");
  const [emirate, setEmirate] = useState(params.get("emirate") || "");
  const [developerId, setDeveloperId] = useState(params.get("developer_id") || "");
  const [propertyType, setPropertyType] = useState(params.get("property_type") || "");
  const [bedsMin, setBedsMin] = useState(params.get("beds") || "");
  const [bathsMin, setBathsMin] = useState(params.get("baths") || "");
  const [priceMax, setPriceMax] = useState(params.get("price_max") || "");
  const [priceMin, setPriceMin] = useState(params.get("price_min") || "");
  const [areaMin, setAreaMin] = useState(params.get("area_min") || "");
  const [areaMax, setAreaMax] = useState(params.get("area_max") || "");
  const [furnishing, setFurnishing] = useState(params.get("furnishing") || "");
  const [view, setView] = useState(params.get("view") || "");
  const [q, setQ] = useState(params.get("q") || "");
  const [sort, setSort] = useState("newest");
  const [showAdv, setShowAdv] = useState(false);
  const [communities, setCommunities] = useState([]);
  const [developers, setDevelopers] = useState([]);
  const saved = useLocalList(savedSearches);

  // Load all communities + developers to feed the dropdowns.
  useEffect(() => {
    (async () => {
      try {
        const [c, d] = await Promise.all([
          api.get("/communities", { params: { limit: 200 } }),
          api.get("/developers"),
        ]);
        setCommunities(c.data.items || []);
        setDevelopers(d.data.items || []);
      } catch { /* ignore */ }
    })();
  }, []);

  const communityOptions = useMemo(() => {
    let list = communities;
    if (emirate) list = list.filter((c) => c.emirate === emirate);
    return [...new Set(list.map((c) => c.name).filter(Boolean))].sort();
  }, [communities, emirate]);

  useEffect(() => {
    (async () => {
      setLoading(true);
      const query = {
        listing_type: label.listing_type,
        community: community || undefined,
        emirate: emirate || undefined,
        developer_id: developerId || undefined,
        property_type: propertyType || undefined,
        bedrooms_min: bedsMin || undefined,
        bathrooms_min: bathsMin || undefined,
        price_max: priceMax || undefined,
        price_min: priceMin || undefined,
        area_min: areaMin || undefined,
        area_max: areaMax || undefined,
        furnishing: furnishing || undefined,
        view: view || undefined,
        q: q || undefined,
      };
      try {
        const { data } = await api.get("/listings", { params: query });
        let list = data.items;
        if (sort === "price_asc") list = [...list].sort((a, b) => a.price - b.price);
        else if (sort === "price_desc") list = [...list].sort((a, b) => b.price - a.price);
        else if (sort === "beds_desc") list = [...list].sort((a, b) => (b.bedrooms || 0) - (a.bedrooms || 0));
        else if (sort === "area_desc") list = [...list].sort((a, b) => (b.area_sqft || 0) - (a.area_sqft || 0));
        setItems(list);
        setTotal(data.total);
      } finally { setLoading(false); }
    })();
  }, [mode, community, emirate, developerId, propertyType, bedsMin, bathsMin, priceMax, priceMin, areaMin, areaMax, furnishing, view, q, sort, label.listing_type]);

  function saveThis() {
    const name = window.prompt("Name this search:", `${label.overline}${community ? ` · ${community}` : ""}${bedsMin ? ` · ${bedsMin}+ bed` : ""}`);
    if (!name) return;
    savedSearches.save(name, { mode, community, emirate, developerId, propertyType, bedsMin, bathsMin, priceMax, priceMin, areaMin, areaMax, furnishing, view, q });
    toast.success("Search saved.");
  }
  function applySaved(s) {
    setCommunity(s.params.community || ""); setPropertyType(s.params.propertyType || "");
    setBedsMin(s.params.bedsMin || ""); setPriceMax(s.params.priceMax || "");
    setPriceMin(s.params.priceMin || ""); setQ(s.params.q || "");
    setEmirate(s.params.emirate || ""); setDeveloperId(s.params.developerId || "");
    setBathsMin(s.params.bathsMin || ""); setAreaMin(s.params.areaMin || "");
    setAreaMax(s.params.areaMax || ""); setFurnishing(s.params.furnishing || "");
    setView(s.params.view || "");
  }
  function clearAll() {
    setCommunity(""); setEmirate(""); setDeveloperId(""); setPropertyType("");
    setBedsMin(""); setBathsMin(""); setPriceMax(""); setPriceMin("");
    setAreaMin(""); setAreaMax(""); setFurnishing(""); setView(""); setQ("");
  }

  return (
    <div data-testid="properties-page">
      <SEO
        title={label.title + " in Dubai"}
        description={`Curated Point Penta ${label.overline.toLowerCase()} mandates across Dubai's most sought-after communities.`}
        path={mode === "buy" ? "/properties" : `/${mode}`}
      />
      <section className="pt-6 pb-10 border-b border-neutral-200">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
          <Breadcrumbs items={[{ name: "Home", path: "/" }, { name: label.overline, path: mode === "buy" ? "/properties" : `/${mode}` }]} />
          <div className="overline text-[#0F3D2E] mb-4">{label.overline}</div>
          <h1 className="font-serif text-4xl lg:text-6xl leading-tight mb-8">{label.title}</h1>

          {mode === "rent" && (
            <div className="mb-8 border border-[#0F3D2E]/25 bg-[#F5F7F6] p-6" data-testid="rent-private-notice">
              <div className="text-xs tracking-[0.24em] uppercase text-[#0F3D2E] mb-2">Private inventory</div>
              <p className="text-neutral-800 text-lg font-medium mb-2">Rentals at Point Penta are matched privately.</p>
              <p className="text-neutral-700 text-sm max-w-2xl">
                We work exclusively with landlords who prefer curated introductions to open marketing. Share your
                brief with an advisor and we&apos;ll shortlist a set of rentals within 24 hours.
              </p>
              <div className="flex gap-3 mt-4">
                <Link to="/contact?interest=rent" className="px-5 py-2.5 bg-[#0F3D2E] text-white text-xs uppercase tracking-[0.2em]" data-testid="rent-contact-btn">Talk to a Point Penta advisor</Link>
                <a href="https://wa.me/971557396664?text=Hi%20Point%20Penta%2C%20I%27m%20looking%20for%20a%20rental" target="_blank" rel="noreferrer" className="px-5 py-2.5 border border-[#0F3D2E] text-[#0F3D2E] text-xs uppercase tracking-[0.2em]">WhatsApp</a>
              </div>
            </div>
          )}

          {/* ─── Redesigned filter bar ───────────────────────────────────
              Primary row: full-width search + Emirate + Community + Type + Beds + Price max
              Advanced panel: developer, baths, furnishing, view, price min, sqft, area max
              Active filters render as removable pills below.
          */}
          <div className="bg-white border border-neutral-200 p-4 lg:p-5 shadow-sm" data-testid="filter-panel">
            <div className="grid grid-cols-1 md:grid-cols-6 gap-2 lg:gap-3">
              <div className="md:col-span-6 flex items-center bg-[#F7F4EE] border border-transparent focus-within:border-[#0F3D2E]">
                <MagnifyingGlass size={18} className="mx-4 text-neutral-500" />
                <input value={q} onChange={(e) => setQ(e.target.value)}
                       placeholder="Search by community, project, reference or developer…"
                       className="flex-1 bg-transparent py-3 text-[#101418] placeholder:text-neutral-500 focus:outline-none pr-4"
                       data-testid="filter-search" />
              </div>
              <FilterSelect testId="filter-emirate" value={emirate} onChange={(v) => { setEmirate(v); setCommunity(""); }} label="Emirate">
                <option value="">All emirates</option>
                {EMIRATES.map((e) => <option key={e} value={e}>{e}</option>)}
              </FilterSelect>
              <FilterSelect testId="filter-community" value={community} onChange={setCommunity} label="Community">
                <option value="">All communities ({communityOptions.length})</option>
                {communityOptions.map((c) => <option key={c} value={c}>{c}</option>)}
              </FilterSelect>
              <FilterSelect testId="filter-type" value={propertyType} onChange={setPropertyType} label="Type">
                <option value="">Any type</option>
                <option value="apartment">Apartment</option>
                <option value="villa">Villa</option>
                <option value="townhouse">Townhouse</option>
                <option value="penthouse">Penthouse</option>
                <option value="office">Office</option>
              </FilterSelect>
              <FilterSelect testId="filter-beds" value={bedsMin} onChange={setBedsMin} label="Bedrooms">
                <option value="">Any beds</option>
                {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}+ beds</option>)}
              </FilterSelect>
              <FilterSelect testId="filter-baths" value={bathsMin} onChange={setBathsMin} label="Bathrooms">
                <option value="">Any baths</option>
                {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}+ baths</option>)}
              </FilterSelect>
              <div>
                <label className="text-[10px] uppercase tracking-[0.2em] text-neutral-500 mb-1 block">Max price (AED)</label>
                <input value={priceMax} onChange={(e) => setPriceMax(e.target.value)} placeholder="e.g. 5000000"
                       type="number" className="w-full bg-white border border-neutral-200 px-3 py-[9px] text-sm text-[#101418] placeholder:text-neutral-400 focus:outline-none focus:border-[#0F3D2E]"
                       data-testid="filter-price-max" />
              </div>
            </div>

            {/* Toolbar */}
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 mt-4 pt-3 border-t border-neutral-100">
              <button onClick={() => setShowAdv(!showAdv)} className="flex items-center gap-1.5 text-xs uppercase tracking-[0.18em] text-neutral-700 hover:text-[#0F3D2E]" data-testid="toggle-advanced">
                <SlidersHorizontal size={14} /> {showAdv ? "Hide" : "More filters"}
              </button>
              <button onClick={saveThis} className="flex items-center gap-1.5 text-xs uppercase tracking-[0.18em] text-neutral-700 hover:text-[#0F3D2E]" data-testid="save-search-btn">
                <BookmarkSimple size={14} /> Save search
              </button>
              <button onClick={clearAll} className="text-xs uppercase tracking-[0.18em] text-neutral-500 hover:text-red-600" data-testid="clear-all-filters">
                Clear all
              </button>
              <div className="flex items-center gap-2 ml-auto text-xs uppercase tracking-[0.18em] text-neutral-600">
                <ArrowsDownUp size={14} />
                <select value={sort} onChange={(e) => setSort(e.target.value)} className="bg-transparent focus:outline-none uppercase tracking-[0.18em]" data-testid="sort-select">
                  {SORTS.map((s) => <option key={s.k} value={s.k}>{s.label}</option>)}
                </select>
              </div>
            </div>

            {/* Advanced (collapsible) */}
            {showAdv && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-4 pt-4 border-t border-neutral-100" data-testid="advanced-filters">
                <FilterSelect testId="filter-developer" value={developerId} onChange={setDeveloperId} label="Developer">
                  <option value="">All developers</option>
                  {developers.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </FilterSelect>
                <FilterSelect testId="filter-furnishing" value={furnishing} onChange={setFurnishing} label="Furnishing">
                  <option value="">Any furnishing</option>
                  {FURNISHINGS.map((f) => <option key={f} value={f.toLowerCase()}>{f}</option>)}
                </FilterSelect>
                <FilterSelect testId="filter-view" value={view} onChange={setView} label="View">
                  <option value="">Any view</option>
                  {VIEWS.map((v) => <option key={v} value={v.toLowerCase()}>{v}</option>)}
                </FilterSelect>
                <div>
                  <label className="text-[10px] uppercase tracking-[0.2em] text-neutral-500 mb-1 block">Min price (AED)</label>
                  <input value={priceMin} onChange={(e) => setPriceMin(e.target.value)} placeholder="0" type="number" className="w-full bg-white border border-neutral-200 px-3 py-[9px] text-sm focus:outline-none focus:border-[#0F3D2E]" data-testid="filter-price-min" />
                </div>
                <div>
                  <label className="text-[10px] uppercase tracking-[0.2em] text-neutral-500 mb-1 block">Min area (sqft)</label>
                  <input value={areaMin} onChange={(e) => setAreaMin(e.target.value)} placeholder="0" type="number" className="w-full bg-white border border-neutral-200 px-3 py-[9px] text-sm focus:outline-none focus:border-[#0F3D2E]" data-testid="filter-area-min" />
                </div>
                <div>
                  <label className="text-[10px] uppercase tracking-[0.2em] text-neutral-500 mb-1 block">Max area (sqft)</label>
                  <input value={areaMax} onChange={(e) => setAreaMax(e.target.value)} placeholder="e.g. 5000" type="number" className="w-full bg-white border border-neutral-200 px-3 py-[9px] text-sm focus:outline-none focus:border-[#0F3D2E]" data-testid="filter-area-max" />
                </div>
              </div>
            )}

            {/* Active filter pills */}
            {(() => {
              const pills = [];
              if (emirate) pills.push({ label: `Emirate: ${emirate}`, clear: () => { setEmirate(""); setCommunity(""); } });
              if (community) pills.push({ label: community, clear: () => setCommunity("") });
              if (propertyType) pills.push({ label: propertyType, clear: () => setPropertyType("") });
              if (bedsMin) pills.push({ label: `${bedsMin}+ beds`, clear: () => setBedsMin("") });
              if (bathsMin) pills.push({ label: `${bathsMin}+ baths`, clear: () => setBathsMin("") });
              if (priceMin) pills.push({ label: `Min AED ${Number(priceMin).toLocaleString()}`, clear: () => setPriceMin("") });
              if (priceMax) pills.push({ label: `Max AED ${Number(priceMax).toLocaleString()}`, clear: () => setPriceMax("") });
              if (areaMin) pills.push({ label: `Min ${areaMin} sqft`, clear: () => setAreaMin("") });
              if (areaMax) pills.push({ label: `Max ${areaMax} sqft`, clear: () => setAreaMax("") });
              if (developerId) {
                const dev = developers.find((d) => d.id === developerId);
                if (dev) pills.push({ label: dev.name, clear: () => setDeveloperId("") });
              }
              if (furnishing) pills.push({ label: furnishing, clear: () => setFurnishing("") });
              if (view) pills.push({ label: `${view} view`, clear: () => setView("") });
              if (q) pills.push({ label: `“${q}”`, clear: () => setQ("") });
              if (pills.length === 0) return null;
              return (
                <div className="mt-4 pt-4 border-t border-neutral-100 flex flex-wrap items-center gap-2" data-testid="active-filters">
                  <span className="text-[10px] uppercase tracking-[0.2em] text-neutral-500 mr-1">Active:</span>
                  {pills.map((p, i) => (
                    <button key={i} onClick={p.clear} className="inline-flex items-center gap-1.5 bg-[#0F3D2E] text-white text-xs px-3 py-1 hover:bg-black">
                      {p.label} <span className="opacity-70">×</span>
                    </button>
                  ))}
                </div>
              );
            })()}
          </div>

          {saved.length > 0 && (
            <div className="mt-4 flex items-center gap-2 flex-wrap">
              <span className="text-xs text-neutral-500">Saved:</span>
              {saved.slice(0, 6).map((s) => (
                <button key={s.id} onClick={() => applySaved(s)} className="text-xs bg-neutral-50 border border-neutral-200 px-3 py-1 hover:border-[#0F3D2E]" data-testid={`saved-search-${s.id}`}>
                  {s.name}
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="py-14">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
          <div className="text-sm text-neutral-500 mb-8" data-testid="results-count">
            {loading ? "Loading…" : `${total} mandate${total === 1 ? "" : "s"} matching`}
          </div>
          {items.length === 0 && !loading ? (
            <div className="border border-neutral-200 p-16 text-center text-neutral-500">
              No matching mandates. Adjust your filters or contact us — we hold many off-market briefs.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-x-8 gap-y-14">
              {items.map((p) => <PropertyCard key={p.id} p={p} />)}
            </div>
          )}

          <RecentlyViewed />
        </div>
      </section>
    </div>
  );
}


function FilterSelect({ label, value, onChange, children, testId }) {
  return (
    <div>
      <label className="text-[10px] uppercase tracking-[0.2em] text-neutral-500 mb-1 block">{label}</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        data-testid={testId}
        className="w-full bg-white border border-neutral-200 px-3 py-[9px] text-sm text-[#101418] focus:outline-none focus:border-[#0F3D2E] cursor-pointer"
      >
        {children}
      </select>
    </div>
  );
}

function RecentlyViewed() {
  const ids = useLocalList(recentlyViewed);
  const [items, setItems] = useState([]);
  useEffect(() => {
    if (!ids.length) { setItems([]); return; }
    Promise.all(ids.slice(0, 6).map((id) => api.get(`/listings/${id}`).then((r) => r.data).catch(() => null)))
      .then((r) => setItems(r.filter(Boolean)));
  }, [ids.join(",")]);
  if (items.length === 0) return null;
  return (
    <div className="mt-20 pt-14 border-t border-neutral-200" data-testid="recently-viewed">
      <h2 className="font-serif text-3xl mb-8">Recently viewed</h2>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        {items.map((p) => (
          <Link key={p.id} to={`/properties/${p.id}`} className="pp-hover-zoom aspect-[4/3] block relative">
            {p.images?.[0] && <img src={p.images[0].startsWith("http") ? p.images[0] : `${process.env.REACT_APP_BACKEND_URL || ""}/api/files/${p.images[0]}`} alt="" className="w-full h-full object-cover" loading="lazy" />}
            <div className="absolute inset-0 bg-gradient-to-t from-black/80 to-transparent"></div>
            <div className="absolute bottom-2 left-2 right-2 text-xs text-white truncate">{p.title}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}

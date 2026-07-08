import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import PropertyCard from "@/components/PropertyCard";
import SEO from "@/components/SEO";
import TestimonialsStrip from "@/components/TestimonialsStrip";
import { ArrowRight, MagnifyingGlass, Buildings, MapTrifold, ChartLineUp, Handshake, Key, ArrowUpRight, ShieldCheck, WhatsappLogo, Article } from "@phosphor-icons/react";
import { useLang } from "@/lib/lang";

const HERO_IMG = "https://images.unsplash.com/photo-1546412414-8035e1776c9a?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1Nzh8MHwxfHNlYXJjaHwzfHxkdWJhaSUyMGx1eHVyeSUyMG1vZGVybiUyMGFyY2hpdGVjdHVyZXxlbnwwfHx8fDE3ODMzMzMzMzN8MA&ixlib=rb-4.1.0&q=85";

// Count-up hook — retained for possible reuse elsewhere.
function useCountUp(target, opts = {}) {
  const { duration = 1400, decimals = 0 } = opts;
  const [value, setValue] = useState(0);
  const nodeRef = useRef(null);
  useEffect(() => {
    if (!nodeRef.current || !target) return;
    const io = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting) {
        const start = performance.now();
        const raf = (now) => {
          const p = Math.min(1, (now - start) / duration);
          const eased = 1 - Math.pow(1 - p, 3);
          setValue(Number((target * eased).toFixed(decimals)));
          if (p < 1) requestAnimationFrame(raf);
        };
        requestAnimationFrame(raf);
        io.disconnect();
      }
    }, { threshold: 0.5 });
    io.observe(nodeRef.current);
    return () => io.disconnect();
  }, [target, duration, decimals]);
  return [value, nodeRef];
}

export default function Home() {
  const [featured, setFeatured] = useState([]);
  const [featuredProjects, setFeaturedProjects] = useState([]);
  const [areas, setAreas] = useState([]);
  const [latestJournal, setLatestJournal] = useState(null);
  const [q, setQ] = useState("");
  const { t } = useLang();

  useEffect(() => {
    (async () => {
      try {
        const [f, fp, ac, jr] = await Promise.all([
          api.get("/listings", { params: { featured: true, limit: 6 } }),
          api.get("/projects", { params: { featured: true } }),
          api.get("/communities", { params: { featured: true, limit: 5 } }),
          api.get("/journal"),
        ]);
        setFeatured(f.data.items);
        setFeaturedProjects((fp.data.items || []).slice(0, 3));
        let communities = ac.data.items || [];
        if (communities.length === 0) {
          const a = await api.get("/areas");
          communities = a.data.items.slice(0, 5);
        }
        setAreas(communities);
        setLatestJournal((jr.data.items || [])[0] || null);
      } catch { /* no-op */ }
    })();
  }, []);

  return (
    <div data-testid="home-page">
      <SEO
        title="Boutique Dubai brokerage"
        description="Point Penta Real Estate — curated Dubai residential, off-plan and commercial mandates for private owners, investors and international families."
        path="/"
      />

      {/* HERO — sits within the opening viewport (min-h-svh minus nav) */}
      <section className="relative bg-white flex flex-col justify-between pt-2 lg:pt-4 pb-6 lg:pb-8" style={{ minHeight: "calc(100svh - 72px)" }}>
        <div className="flex-1 max-w-[1440px] mx-auto px-6 lg:px-12 grid lg:grid-cols-12 gap-6 lg:gap-14 items-center w-full">
          <div className="lg:col-span-7 pp-reveal">
            <div className="overline text-[#0F3D2E] mb-4 lg:mb-6">Point Penta · Dubai · Est. 2026</div>
            <h1 className="font-serif text-4xl sm:text-6xl lg:text-[92px] xl:text-[108px] leading-[0.95] tracking-tight text-[#101418] mb-6 lg:mb-8 break-words">
              {t("home.hero1")}<br />
              <span className="italic text-neutral-500">{t("home.hero2")}</span>
            </h1>
            <p className="text-neutral-600 text-base sm:text-lg max-w-xl leading-relaxed mb-6 lg:mb-8">
              {t("home.intro")}
            </p>

            <form
              onSubmit={(e) => { e.preventDefault(); window.location.href = `/properties?q=${encodeURIComponent(q)}`; }}
              className="flex items-stretch bg-white border border-[#E8E3D8] w-full max-w-2xl shadow-sm"
              data-testid="hero-search"
            >
              <div className="pl-4 sm:pl-5 flex items-center text-neutral-400"><MagnifyingGlass size={20} /></div>
              <input
                value={q} onChange={(e) => setQ(e.target.value)}
                placeholder={t("home.searchPlaceholder")}
                className="flex-1 min-w-0 bg-transparent px-3 sm:px-4 py-3 sm:py-4 text-sm sm:text-base text-[#101418] placeholder:text-neutral-400 focus:outline-none"
                data-testid="hero-search-input"
              />
              <button className="px-4 sm:px-8 bg-[#0F3D2E] text-white text-sm sm:text-base tracking-wide hover:bg-black transition-colors" data-testid="hero-search-btn">{t("cta.search")}</button>
            </form>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 mt-4 lg:mt-6 text-sm text-neutral-600">
              <Link to="/properties" className="hover:text-[#0F3D2E]">{t("nav.buy")}</Link>
              <span className="text-neutral-300">/</span>
              <Link to="/rent" className="hover:text-[#0F3D2E]">{t("nav.rent")}</Link>
              <span className="text-neutral-300">/</span>
              <Link to="/projects" className="hover:text-[#0F3D2E]">{t("nav.projects")}</Link>
              <span className="text-neutral-300">/</span>
              <Link to="/commercial" className="hover:text-[#0F3D2E]">Commercial</Link>
            </div>
          </div>

          <div className="lg:col-span-5 relative">
            <div className="pp-hover-zoom aspect-[3/4] lg:aspect-[4/5] shadow-xl">
              <img src={HERO_IMG} alt="Dubai skyline" className="w-full h-full object-cover" loading="eager" />
            </div>
          </div>
        </div>

        {/* Action bar — sits at the bottom of the opening viewport */}
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12 mt-6 lg:mt-10 w-full">
          <div className="grid grid-cols-1 md:grid-cols-3 border-t border-[#E8E3D8] divide-y md:divide-y-0 md:divide-x divide-[#E8E3D8]">
            {/* 1 — Free valuation */}
            <Link to="/valuation" data-testid="hero-action-valuation"
                  className="group flex items-start gap-4 py-6 lg:py-8 px-6 lg:px-8 hover:bg-[#0F3D2E] transition-colors">
              <ShieldCheck size={26} className="text-[#0F3D2E] group-hover:text-[#C5A572] mt-1 transition-colors flex-shrink-0" weight="thin" />
              <div className="flex-1 min-w-0">
                <div className="overline text-neutral-500 group-hover:text-[#C5A572] transition-colors mb-1">Free · No obligation</div>
                <div className="font-serif text-xl text-[#101418] group-hover:text-white transition-colors">Book a property valuation</div>
                <div className="text-sm text-neutral-500 group-hover:text-white/70 transition-colors mt-1">RERA-licensed advisors · 24-hour turnaround</div>
              </div>
              <ArrowRight size={18} className="text-neutral-400 group-hover:text-[#C5A572] group-hover:translate-x-1 transition-all mt-2 flex-shrink-0" />
            </Link>

            {/* 2 — Latest journal (real content, no vanity numbers) */}
            <Link to={latestJournal ? `/journal/${latestJournal.slug}` : "/journal"} data-testid="hero-action-journal"
                  className="group flex items-start gap-4 py-6 lg:py-8 px-6 lg:px-8 hover:bg-[#0F3D2E] transition-colors">
              <Article size={26} className="text-[#0F3D2E] group-hover:text-[#C5A572] mt-1 transition-colors flex-shrink-0" weight="thin" />
              <div className="flex-1 min-w-0">
                <div className="overline text-neutral-500 group-hover:text-[#C5A572] transition-colors mb-1">Latest insight</div>
                <div className="font-serif text-xl text-[#101418] group-hover:text-white transition-colors line-clamp-2">
                  {latestJournal?.title || "Weekly Dubai market intelligence"}
                </div>
                <div className="text-sm text-neutral-500 group-hover:text-white/70 transition-colors mt-1">From the Point Penta research desk</div>
              </div>
              <ArrowRight size={18} className="text-neutral-400 group-hover:text-[#C5A572] group-hover:translate-x-1 transition-all mt-2 flex-shrink-0" />
            </Link>

            {/* 3 — Direct WhatsApp to office */}
            <a href="https://wa.me/971557396664?text=Hi%20Point%20Penta%2C%20I%27d%20like%20to%20speak%20to%20an%20advisor" target="_blank" rel="noreferrer"
               data-testid="hero-action-whatsapp"
               className="group flex items-start gap-4 py-6 lg:py-8 px-6 lg:px-8 hover:bg-[#0F3D2E] transition-colors">
              <WhatsappLogo size={26} className="text-[#0F3D2E] group-hover:text-[#C5A572] mt-1 transition-colors flex-shrink-0" weight="thin" />
              <div className="flex-1 min-w-0">
                <div className="overline text-neutral-500 group-hover:text-[#C5A572] transition-colors mb-1">Mon–Sat · 9:00–19:00 GST</div>
                <div className="font-serif text-xl text-[#101418] group-hover:text-white transition-colors">Speak to a partner</div>
                <div className="text-sm text-neutral-500 group-hover:text-white/70 transition-colors mt-1">Direct WhatsApp · +971 55 739 6664</div>
              </div>
              <ArrowRight size={18} className="text-neutral-400 group-hover:text-[#C5A572] group-hover:translate-x-1 transition-all mt-2 flex-shrink-0" />
            </a>
          </div>
        </div>
      </section>

      {/* MANIFESTO */}
      <section className="py-24 lg:py-32 border-t border-[#E8E3D8] bg-[#101418] text-white overflow-hidden">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
          <div className="grid md:grid-cols-12 gap-10 lg:gap-16 items-start">
            <div className="md:col-span-5 md:sticky md:top-24">
              <div className="overline text-[#C5A572] mb-6">Manifesto · 01</div>
              <h2 className="font-serif text-4xl lg:text-6xl leading-[1.05] mb-10">
                We do not sell property.<br />
                <span className="italic text-neutral-400">We advise on where to live.</span>
              </h2>
              <p className="text-neutral-400 text-lg leading-relaxed max-w-lg">
                Point Penta was built on the belief that Dubai deserves a brokerage that treats every mandate as its own — with the same discipline a private bank brings to wealth.
              </p>
            </div>
            <div className="md:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
              {[
                { n: "01", title: "No portals", copy: "You will not find our best mandates on Bayut or Property Finder. Curated inventory only." },
                { n: "02", title: "No listings farm", copy: "Six senior advisors. No junior brokers spraying leads. Every enquiry meets a partner." },
                { n: "03", title: "Aligned incentives", copy: "We charge for outcomes, not activity. Our fee structure rewards long-term client value." },
                { n: "04", title: "Institutional rigour", copy: "Investment memos, yield modelling, and due diligence — the standard used by family offices." },
              ].map((tile) => (
                <div key={tile.n} className="group relative border border-neutral-800 hover:border-[#C5A572] p-8 transition-all duration-500 hover:-translate-y-1">
                  <div className="font-serif text-6xl text-neutral-700 group-hover:text-[#C5A572] transition-colors mb-4">{tile.n}</div>
                  <h3 className="font-serif text-xl mb-3 text-white">{tile.title}</h3>
                  <p className="text-sm text-neutral-400 leading-relaxed">{tile.copy}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* FEATURED RESIDENCES */}
      <section className="py-24 lg:py-32 bg-[#F7F4EE]">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
          <div className="flex items-end justify-between mb-12">
            <div>
              <div className="overline text-[#0F3D2E] mb-4">Currently on file</div>
              <h2 className="font-serif text-4xl lg:text-5xl leading-tight text-[#101418]">Featured residences</h2>
            </div>
            <Link to="/properties" className="hidden md:flex items-center gap-2 text-sm text-neutral-600 hover:text-[#0F3D2E]" data-testid="home-view-all">
              View all mandates <ArrowRight size={16} />
            </Link>
          </div>
          {featured.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-x-8 gap-y-14">
              {featured.map((p) => <PropertyCard key={p.id} p={p} />)}
            </div>
          ) : (
            <div className="border border-dashed border-neutral-300 bg-white p-14 text-center text-neutral-500 text-sm">
              No mandates featured yet — mark listings as <em>Featured</em> in the admin dashboard to surface them here.
            </div>
          )}
        </div>
      </section>

      {/* FEATURED PROJECTS — NEW */}
      {featuredProjects.length > 0 && (
        <section className="py-24 lg:py-32 border-t border-[#E8E3D8] bg-white">
          <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
            <div className="grid md:grid-cols-12 gap-8 mb-12 items-end">
              <div className="md:col-span-8">
                <div className="overline text-[#0F3D2E] mb-4">Off-plan spotlight</div>
                <h2 className="font-serif text-4xl lg:text-5xl leading-tight text-[#101418]">
                  Featured projects.<br />
                  <span className="italic text-neutral-500">Priority allocation still open.</span>
                </h2>
              </div>
              <div className="md:col-span-4 md:text-right">
                <Link to="/projects" className="inline-flex items-center gap-2 text-sm text-[#0F3D2E] border-b border-[#0F3D2E] pb-1 hover:gap-3 transition-all" data-testid="view-all-projects">
                  Explore all projects <ArrowRight size={16} />
                </Link>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {featuredProjects.map((p) => (
                <Link key={p.slug} to={`/projects/${p.slug}`} data-testid={`featured-project-${p.slug}`}
                      className="group relative overflow-hidden aspect-[4/5] block">
                  <img src={p.hero_image || HERO_IMG} alt={p.name}
                       className="absolute inset-0 w-full h-full object-cover transition-transform duration-[900ms] group-hover:scale-105"
                       loading="lazy"
                       onError={(e) => { e.currentTarget.src = HERO_IMG; }} />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/95 via-black/40 to-transparent"></div>
                  <div className="absolute top-4 left-4 flex gap-2">
                    <span className="text-[10px] uppercase tracking-[0.2em] bg-[#C5A572] text-black px-2 py-1">Featured</span>
                    {p.status && <span className="text-[10px] uppercase tracking-[0.2em] bg-white/90 text-[#0F3D2E] px-2 py-1">{p.status}</span>}
                  </div>
                  <div className="absolute inset-0 p-6 flex flex-col justify-end text-white">
                    <div className="overline text-[#C5A572] mb-2">{p.developer_slug ? p.developer_slug.replace(/-/g, " ") : "Off-plan"}</div>
                    <h3 className="font-serif text-2xl lg:text-3xl leading-tight">{p.name}</h3>
                    {p.community && <p className="text-sm text-white/70 mt-1">{p.community}</p>}
                    {p.starting_price && <p className="text-sm text-white/90 mt-3">from AED {Number(p.starting_price).toLocaleString()}</p>}
                    <div className="mt-4 flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-white/90 opacity-0 -translate-y-1 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-500">
                      View project <ArrowUpRight size={14} />
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* COMMUNITIES */}
      <section className="py-24 lg:py-32 border-t border-[#E8E3D8] bg-gradient-to-b from-white to-[#F7F4EE]">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
          <div className="grid md:grid-cols-12 gap-8 mb-14 items-end">
            <div className="md:col-span-8">
              <div className="overline text-[#0F3D2E] mb-4">Where we operate</div>
              <h2 className="font-serif text-4xl lg:text-6xl leading-[1.05] text-[#101418]">
                {areas.length === 5 ? "Five" : areas.length} neighbourhood{areas.length === 1 ? "" : "s"}.<br />
                <span className="italic text-neutral-500">Every kind of Dubai.</span>
              </h2>
            </div>
            <div className="md:col-span-4 md:text-right">
              <Link to="/areas" className="inline-flex items-center gap-2 text-sm text-[#0F3D2E] border-b border-[#0F3D2E] pb-1 hover:gap-3 transition-all" data-testid="view-all-areas">
                Explore all communities <ArrowRight size={16} />
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-6 auto-rows-[16rem] lg:auto-rows-[20rem] gap-3 lg:gap-4">
            {areas.map((a, i) => {
              const spans = [
                "col-span-2 row-span-2",
                "col-span-2 lg:col-span-2 row-span-1",
                "col-span-2 lg:col-span-2 row-span-1",
                "col-span-2 lg:col-span-2 row-span-1",
                "col-span-2 lg:col-span-2 row-span-1",
              ];
              return (
                <Link key={a.slug} to={`/areas/${a.slug}`} data-testid={`area-tile-${a.slug}`}
                      className={`pp-hover-zoom relative overflow-hidden group ${spans[i] || "col-span-2 row-span-1"}`}>
                  <img src={a.hero_image} alt={a.name}
                       className="absolute inset-0 w-full h-full object-cover transition-transform duration-[900ms] group-hover:scale-105"
                       loading="lazy" />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/95 via-black/50 to-transparent"></div>
                  <div className="absolute inset-0 p-6 lg:p-7 flex flex-col justify-end text-white">
                    <div className="overline text-[#C5A572] mb-2">{i === 0 ? "Featured community" : "Community"}</div>
                    <h3 className="font-serif text-2xl lg:text-3xl leading-tight">{a.name}</h3>
                    <p className={`text-sm text-white/80 mt-2 max-w-md ${i === 0 ? "block" : "hidden lg:block"} line-clamp-2`}>{a.tagline}</p>
                    <div className="mt-4 h-px w-10 bg-[#C5A572] transition-all duration-500 group-hover:w-24"></div>
                    <div className="mt-3 flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-white/90 opacity-0 -translate-y-1 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-500">
                      View area guide <ArrowRight size={14} />
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* SERVICES */}
      <section className="py-24 lg:py-32 border-t border-[#E8E3D8]">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
          <div className="overline text-[#0F3D2E] mb-4">What we do</div>
          <h2 className="font-serif text-4xl lg:text-5xl leading-tight mb-14 text-[#101418]">Five ways we work.</h2>
          <div className="grid md:grid-cols-2 lg:grid-cols-5 gap-6">
            {[
              { icon: Buildings, title: "Sales & Advisory", copy: "Discreet, off-market and on-market mandates across Dubai.", to: "/services" },
              { icon: Handshake, title: "Leasing", copy: "Residential and commercial leasing with tenant vetting.", to: "/rent" },
              { icon: MapTrifold, title: "Off-plan", copy: "Curated developer launches, priority allocation.", to: "/projects" },
              { icon: ChartLineUp, title: "Investment desk", copy: "Yield modelling, portfolio construction, Golden Visa strategy.", to: "/calculators" },
              { icon: Key, title: "Property management", copy: "Hand-off management for owners abroad — tenants, snagging, service charges.", to: "/services" },
            ].map(({ icon: Icon, title, copy, to }) => (
              <Link to={to} key={title} className="group block border border-[#E8E3D8] p-8 hover:border-[#0F3D2E] transition-colors bg-white">
                <Icon size={28} className="text-[#0F3D2E] mb-6" weight="thin" />
                <h3 className="font-serif text-2xl mb-3 group-hover:text-[#0F3D2E] text-[#101418]">{title}</h3>
                <p className="text-sm text-neutral-600 leading-relaxed">{copy}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <TestimonialsStrip />

      {/* CTA */}
      <section className="relative py-32 border-t border-[#E8E3D8]">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12 grid md:grid-cols-12 gap-10 items-end">
          <div className="md:col-span-7">
            <div className="overline text-[#0F3D2E] mb-4">Enquire</div>
            <h2 className="font-serif text-4xl lg:text-6xl leading-tight text-[#101418]">
              Selling, buying, or simply<br />
              <span className="italic text-neutral-500">curious about a number?</span>
            </h2>
          </div>
          <div className="md:col-span-5 flex flex-col gap-4">
            <Link to="/valuation" className="px-6 py-4 bg-[#0F3D2E] text-white text-center tracking-wide hover:bg-black transition-colors" data-testid="cta-valuation">
              Free property valuation
            </Link>
            <Link to="/contact" className="px-6 py-4 border border-[#0F3D2E] text-[#0F3D2E] text-center tracking-wide hover:bg-[#0F3D2E] hover:text-white transition-colors" data-testid="cta-speak-advisor">
              Speak to an advisor
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}

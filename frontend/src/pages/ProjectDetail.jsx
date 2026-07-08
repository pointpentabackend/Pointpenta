import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { api } from "@/lib/api";
import SEO from "@/components/SEO";
import Breadcrumbs from "@/components/Breadcrumbs";
import PropertyCard from "@/components/PropertyCard";
import WhatsAppButton from "@/components/WhatsAppButton";
import LeadForm from "@/components/LeadForm";
import { breadcrumbSchema } from "@/lib/schema";
import { CheckCircle, Warning } from "@phosphor-icons/react";

// Editorial fallback used for any project seeded/imported without a hero image.
const FALLBACK_HERO = "https://images.unsplash.com/photo-1518684079-3c830dcef090?w=1920";
const FALLBACK_DESC = "Detailed developer briefing is being prepared. Register your interest below and a Point Penta advisor will share the full sales pack — floor plates, unit mix, payment plan and amenity schedule — within one business day.";

export default function ProjectDetail() {
  const { slug } = useParams();
  const [p, setP] = useState(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    setP(null); setNotFound(false);
    api.get(`/projects/${slug}`)
      .then((r) => setP(r.data))
      .catch((err) => {
        if (err?.response?.status === 404) setNotFound(true);
        else setP({ _error: true });
      });
  }, [slug]);

  if (notFound) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center text-center px-6" data-testid="project-not-found">
        <Warning size={40} className="text-[#0F3D2E] mb-4" weight="thin" />
        <h1 className="font-serif text-3xl mb-3">Project not found</h1>
        <p className="text-neutral-500 max-w-md mb-6">The project you&apos;re looking for isn&apos;t on our books yet. Browse the full catalogue below.</p>
        <Link to="/projects" className="px-6 py-3 bg-[#0F3D2E] text-white text-sm uppercase tracking-[0.2em]">All projects</Link>
      </div>
    );
  }
  if (!p) return <div className="min-h-[60vh] flex items-center justify-center text-neutral-500">Loading…</div>;
  if (p._error) return <div className="min-h-[60vh] flex items-center justify-center text-neutral-500">We couldn&apos;t load this project. Please try again.</div>;

  const heroImage = p.hero_image || FALLBACK_HERO;
  const description = p.description || FALLBACK_DESC;
  const crumbs = [{ name: "Home", path: "/" }, { name: "Projects", path: "/projects" }, { name: p.name, path: `/projects/${slug}` }];

  return (
    <div data-testid={`project-detail-${slug}`}>
      <SEO title={p.name} description={description.slice(0, 160)} path={`/projects/${slug}`} image={heroImage} schema={breadcrumbSchema(crumbs)} />
      <section className="relative min-h-[60vh] flex items-end overflow-hidden bg-[#101418]">
        <img src={heroImage} alt={p.name} className="absolute inset-0 w-full h-full object-cover" onError={(e) => { e.currentTarget.src = FALLBACK_HERO; }} />
        <div className="absolute inset-0 bg-gradient-to-t from-black via-black/60 to-transparent"></div>
        <div className="relative max-w-[1440px] mx-auto px-6 lg:px-12 pb-16 w-full text-white">
          <Breadcrumbs items={crumbs} />
          <div className="overline text-[#C5A572] mb-3">
            {[p.developer?.name, p.status, p.handover && `Handover ${p.handover}`].filter(Boolean).join(" · ")}
          </div>
          <h1 className="font-serif text-4xl sm:text-5xl lg:text-7xl leading-tight max-w-4xl text-white">{p.name}</h1>
          {p.starting_price && (
            <div className="mt-4 text-white/80 font-serif text-xl">from AED {Number(p.starting_price).toLocaleString()}</div>
          )}
        </div>
      </section>

      <section className="py-14 border-b border-neutral-200">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12 grid lg:grid-cols-3 gap-10 lg:gap-12">
          <div className="lg:col-span-2 space-y-8">
            <div>
              <div className="overline text-[#0F3D2E] mb-3">About the project</div>
              <p className={`leading-relaxed text-lg ${p.description ? "text-neutral-800" : "text-neutral-500 italic"}`}>{description}</p>
            </div>

            {p.amenities?.length > 0 && (
              <div>
                <div className="overline text-[#0F3D2E] mb-3">Amenities</div>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                  {p.amenities.map((a) => (
                    <div key={a} className="flex items-center gap-2 text-sm text-neutral-700"><CheckCircle size={16} weight="fill" className="text-[#0F3D2E] flex-shrink-0" /> {a}</div>
                  ))}
                </div>
              </div>
            )}

            {p.gallery?.length > 0 && (
              <div>
                <div className="overline text-[#0F3D2E] mb-3">Gallery</div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {p.gallery.slice(0, 4).map((g, i) => (
                    <img key={i} src={g} alt={`${p.name} — ${i + 1}`} className="w-full aspect-[4/3] object-cover" loading="lazy" />
                  ))}
                </div>
              </div>
            )}

            {p.developer && (
              <div className="border-t border-neutral-200 pt-8">
                <div className="overline text-[#0F3D2E] mb-3">Developer</div>
                <Link to={`/developers/${p.developer.slug}`} className="font-serif text-2xl hover:text-[#0F3D2E]">{p.developer.name}</Link>
                {p.developer.bio && <p className="text-neutral-500 mt-2 text-sm">{p.developer.bio}</p>}
              </div>
            )}
          </div>

          <aside>
            <div className="lg:sticky lg:top-28 space-y-4">
              <div className="border border-neutral-200 p-6 space-y-3">
                <Stat label="Community" value={p.community} />
                <Stat label="Unit mix" value={p.unit_mix} />
                <Stat label="Payment plan" value={p.payment_plan} />
                <Stat label="Handover" value={p.handover} />
              </div>
              <WhatsAppButton className="w-full" message={`Hi Point Penta, I'd like priority allocation on ${p.name}.`} testId={`whatsapp-project-${slug}`} />
              <div className="border border-neutral-200 p-6">
                <div className="overline text-[#0F3D2E] mb-3">Register interest</div>
                <LeadForm source={`project-${slug}`} interest="off-plan" testIdPrefix={`project-lead-${slug}`} submitLabel="Register interest" />
              </div>
            </div>
          </aside>
        </div>
      </section>

      {p.listings?.length > 0 && (
        <section className="py-14">
          <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
            <h2 className="font-serif text-3xl sm:text-4xl mb-8">Current mandates in {p.name}</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-x-8 gap-y-14">
              {p.listings.map((l) => <PropertyCard key={l.id} p={l} />)}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="flex justify-between items-baseline border-b border-neutral-200 pb-2 text-sm gap-3">
      <span className="text-neutral-500 uppercase tracking-wider text-xs flex-shrink-0">{label}</span>
      <span className="text-neutral-800 text-right max-w-[60%]">{value || "—"}</span>
    </div>
  );
}

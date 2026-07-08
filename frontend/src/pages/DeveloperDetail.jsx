import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { api } from "@/lib/api";
import SEO from "@/components/SEO";
import Breadcrumbs from "@/components/Breadcrumbs";
import PropertyCard from "@/components/PropertyCard";
import { breadcrumbSchema } from "@/lib/schema";

export default function DeveloperDetail() {
  const { slug } = useParams();
  const [d, setD] = useState(null);
  useEffect(() => { api.get(`/developers/${slug}`).then((r) => setD(r.data)); }, [slug]);
  if (!d) return <div className="min-h-[60vh] flex items-center justify-center text-neutral-500">Loading…</div>;
  const crumbs = [{ name: "Home", path: "/" }, { name: "Developers", path: "/developers" }, { name: d.name, path: `/developers/${slug}` }];
  const description = d.description || d.bio;
  const founded = d.year_established || d.founded;
  return (
    <div data-testid={`dev-detail-${slug}`}>
      <SEO title={d.name} description={description?.slice(0, 160)} path={`/developers/${slug}`} image={d.hero_image || d.logo} schema={breadcrumbSchema(crumbs)} />
      {d.hero_image ? (
        <section className="relative min-h-[55vh] flex items-end overflow-hidden">
          <img src={d.hero_image} alt={d.name} className="absolute inset-0 w-full h-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-t from-black via-black/60 to-transparent"></div>
          <div className="relative max-w-[1440px] mx-auto px-6 lg:px-12 pb-16 w-full text-white">
            <Breadcrumbs items={crumbs} />
            {founded && <div className="overline text-white/85 mb-4">Developer · Est. {founded}</div>}
            <h1 className="font-serif text-5xl lg:text-7xl leading-tight max-w-4xl text-white">{d.name}</h1>
          </div>
        </section>
      ) : (
        <section className="pt-8 pb-12 border-b border-neutral-200 bg-white">
          <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
            <Breadcrumbs items={crumbs} />
            <div className="flex items-start gap-6 mt-6">
              {d.logo && (
                <div className="w-28 h-28 border border-neutral-200 bg-white flex items-center justify-center p-3 flex-shrink-0" data-testid="dev-logo">
                  <img src={d.logo} alt={d.name} className="max-w-full max-h-full object-contain" />
                </div>
              )}
              <div>
                {founded && <div className="overline text-[#0F3D2E] mb-3">Developer · Est. {founded}</div>}
                <h1 className="font-serif text-4xl lg:text-6xl leading-tight text-[#101418]">{d.name}</h1>
                <div className="text-sm text-neutral-500 mt-2">
                  {d.emirate}{d.headquarters ? ` · ${d.headquarters}` : ""}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}
      <section className="py-14 border-b border-neutral-200">
        <div className="max-w-[1000px] mx-auto px-6 lg:px-12 grid md:grid-cols-3 gap-8">
          <div className="md:col-span-2">
            {description && <p className="text-neutral-700 leading-relaxed text-lg">{description}</p>}
            {d.website && <a href={d.website} target="_blank" rel="noopener noreferrer" className="inline-block mt-6 text-sm text-[#0F3D2E] hover:underline" data-testid="dev-website">Visit developer website →</a>}
          </div>
          <aside className="border border-neutral-200 p-5 space-y-3 text-sm h-fit">
            {d.headquarters && <div><div className="overline text-neutral-500 mb-1">Headquarters</div><div>{d.headquarters}</div></div>}
            {founded && <div><div className="overline text-neutral-500 mb-1">Established</div><div>{founded}</div></div>}
            {(d.emirates_of_operation?.length > 0) && (
              <div>
                <div className="overline text-neutral-500 mb-1">Emirates of operation</div>
                <div>{d.emirates_of_operation.join(", ")}</div>
              </div>
            )}
            {d.website && (
              <div>
                <div className="overline text-neutral-500 mb-1">Website</div>
                <a href={d.website} target="_blank" rel="noopener noreferrer" className="text-[#0F3D2E] hover:underline break-all">{d.website.replace(/^https?:\/\//, "")}</a>
              </div>
            )}
          </aside>
        </div>
      </section>
      {d.projects?.length > 0 && (
        <section className="py-14 border-b border-neutral-200">
          <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
            <h2 className="font-serif text-4xl mb-8">Signature projects</h2>
            <div className="grid md:grid-cols-3 gap-6">
              {d.projects.map((p) => (
                <Link key={p.slug} to={`/projects/${p.slug}`} className="group block border border-neutral-200 hover:border-[#0F3D2E] transition-colors" data-testid={`dev-project-${p.slug}`}>
                  <div className="pp-hover-zoom aspect-[4/3]">
                    {p.hero_image && <img src={p.hero_image} alt={p.name} className="w-full h-full object-cover" loading="lazy" />}
                  </div>
                  <div className="p-5">
                    <div className="overline text-[#0F3D2E] mb-1">{p.status}</div>
                    <h3 className="font-serif text-xl group-hover:text-[#0F3D2E]">{p.name}</h3>
                    {p.starting_price && <div className="text-xs text-neutral-500 mt-2">From AED {Number(p.starting_price).toLocaleString()} · {p.community}</div>}
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}
      {d.listings?.length > 0 && (
        <section className="py-14">
          <div className="max-w-[1440px] mx-auto px-6 lg:px-12">
            <h2 className="font-serif text-4xl mb-8">Available mandates by {d.name}</h2>
            <div className="grid md:grid-cols-3 gap-x-8 gap-y-14">
              {d.listings.map((p) => <PropertyCard key={p.id} p={p} />)}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Link } from "react-router-dom";
import { ChartBar, Eye, TrendUp, Bell } from "@phosphor-icons/react";

export default function Analytics() {
  const [data, setData] = useState(null);
  useEffect(() => { api.get("/admin/analytics").then((r) => setData(r.data)); }, []);
  if (!data) return <div className="p-10 text-gray-500">Loading…</div>;
  const { totals, top_listings, lead_stages, communities, daily_leads } = data;
  const maxDaily = Math.max(1, ...daily_leads.map((d) => d.count));

  return (
    <div className="p-10" data-testid="admin-analytics">
      <div className="mb-8">
        <div className="text-xs tracking-[0.24em] uppercase text-gray-500 mb-1">Reporting</div>
        <h1 className="font-serif text-4xl">Analytics</h1>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10">
        <Card icon={TrendUp} label="Published mandates" value={totals.published_listings} />
        <Card icon={Eye} label="Pending review" value={totals.pending_listings} />
        <Card icon={ChartBar} label="Total leads" value={totals.total_leads} />
        <Card icon={Bell} label="Unread alerts" value={totals.unread_notifications} />
      </div>

      <div className="grid lg:grid-cols-2 gap-6 mb-6">
        {/* Daily leads */}
        <div className="border border-[#E5E7EB] bg-white p-6">
          <div className="flex items-center justify-between mb-6">
            <h2 className="font-serif text-2xl">Leads · last 14 days</h2>
            <span className="text-xs text-gray-500">{daily_leads.reduce((s, d) => s + d.count, 0)} total</span>
          </div>
          <div className="flex items-end gap-1 h-40" data-testid="analytics-daily-chart">
            {daily_leads.length === 0 && <div className="text-sm text-gray-400">No lead activity yet.</div>}
            {daily_leads.map((d) => (
              <div key={d.date} className="flex-1 flex flex-col items-center justify-end">
                <div className="w-full bg-white" style={{ height: `${(d.count / maxDaily) * 100}%`, minHeight: "2px" }} />
                <div className="text-[9px] text-gray-400 mt-1 rotate-45 origin-left">{d.date.slice(5)}</div>
              </div>
            ))}
          </div>
        </div>
        {/* Lead stages */}
        <div className="border border-[#E5E7EB] bg-white p-6">
          <h2 className="font-serif text-2xl mb-6">Lead pipeline</h2>
          <div className="space-y-3">
            {["new","contacted","qualified","viewing","offer","closed"].map((s) => {
              const c = lead_stages[s] || 0;
              const total = Object.values(lead_stages).reduce((a, b) => a + b, 0) || 1;
              return (
                <div key={s} data-testid={`analytics-stage-${s}`}>
                  <div className="flex items-center justify-between text-sm mb-1">
                    <span className="capitalize">{s}</span>
                    <span className="text-gray-500">{c}</span>
                  </div>
                  <div className="h-1.5 bg-gray-100">
                    <div className="h-full bg-[#0F3D2E]" style={{ width: `${(c / total) * 100}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Top listings */}
        <div className="border border-[#E5E7EB] bg-white p-6">
          <h2 className="font-serif text-2xl mb-6">Top viewed mandates</h2>
          <div className="divide-y divide-[#E5E7EB]">
            {top_listings.length === 0 && <div className="text-sm text-gray-400">No views yet.</div>}
            {top_listings.map((l) => (
              <Link key={l.id} to={`/properties/${l.id}`} className="flex items-center justify-between py-3 hover:bg-gray-50 -mx-2 px-2" data-testid={`analytics-top-${l.id}`}>
                <div>
                  <div className="text-sm font-medium">{l.title}</div>
                  <div className="text-xs text-gray-500">{l.community} · {l.reference}</div>
                </div>
                <div className="flex items-center gap-1 text-sm text-gray-600">
                  <Eye size={14} /> {l.views}
                </div>
              </Link>
            ))}
          </div>
        </div>
        {/* Community distribution */}
        <div className="border border-[#E5E7EB] bg-white p-6">
          <h2 className="font-serif text-2xl mb-6">Inventory by community</h2>
          <div className="space-y-3">
            {communities.map((c) => {
              const max = Math.max(...communities.map((x) => x.count));
              return (
                <div key={c.community} data-testid={`analytics-community-${c.community?.replace(/\s+/g,'-')}`}>
                  <div className="flex items-center justify-between text-sm mb-1">
                    <span>{c.community}</span>
                    <span className="text-gray-500">{c.count} · avg AED {Math.round(c.avg_price).toLocaleString()}</span>
                  </div>
                  <div className="h-1.5 bg-gray-100">
                    <div className="h-full bg-white" style={{ width: `${(c.count / max) * 100}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

function Card({ icon: Icon, label, value }) {
  return (
    <div className="border border-[#E5E7EB] bg-white p-6" data-testid={`analytics-card-${label.toLowerCase().replace(/\s+/g,'-')}`}>
      <div className="flex items-center justify-between mb-4">
        <Icon size={22} className="text-gray-400" weight="thin" />
      </div>
      <div className="font-serif text-4xl mb-1">{value}</div>
      <div className="text-xs tracking-wider uppercase text-gray-500">{label}</div>
    </div>
  );
}

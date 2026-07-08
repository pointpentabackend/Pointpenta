import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { toast } from "sonner";

const STAGES = [
  { key: "new", label: "New" },
  { key: "contacted", label: "Contacted" },
  { key: "qualified", label: "Qualified" },
  { key: "viewing", label: "Viewing" },
  { key: "offer", label: "Offer" },
  { key: "closed", label: "Closed" },
];

export default function Leads() {
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(null);

  async function load() {
    const { data } = await api.get("/admin/leads");
    setItems(data.items);
  }
  useEffect(() => { load(); }, []);

  async function moveTo(id, stage) {
    await api.put(`/admin/leads/${id}`, { stage });
    setItems((prev) => prev.map((l) => (l.id === id ? { ...l, stage } : l)));
    toast.success(`Moved to ${stage}`);
  }

  async function saveNotes() {
    if (!selected) return;
    await api.put(`/admin/leads/${selected.id}`, { notes: selected.notes || "" });
    toast.success("Notes saved");
    load();
  }

  return (
    <div className="p-10" data-testid="admin-leads">
      <div className="mb-8">
        <div className="text-xs tracking-[0.24em] uppercase text-gray-500 mb-1">CRM</div>
        <h1 className="font-serif text-4xl">Leads</h1>
      </div>

      <div className="grid grid-cols-6 gap-4 overflow-x-auto pb-4">
        {STAGES.map((col) => {
          const list = items.filter((i) => (i.stage || "new") === col.key);
          return (
            <div key={col.key} className="bg-gray-50 border border-gray-200 min-h-[70vh]" data-testid={`kanban-col-${col.key}`}>
              <div className="px-4 py-3 border-b border-gray-200 flex items-center justify-between">
                <span className="text-xs uppercase tracking-wider">{col.label}</span>
                <span className="text-xs text-gray-500">{list.length}</span>
              </div>
              <div className="p-2 space-y-2">
                {list.map((l) => (
                  <button
                    key={l.id} onClick={() => setSelected(l)}
                    className="w-full text-left bg-white border border-gray-200 p-3 hover:border-[#0B0E14] transition-colors"
                    data-testid={`lead-card-${l.id}`}
                  >
                    <div className="text-sm font-medium">{l.name}</div>
                    <div className="text-xs text-gray-500 truncate">{l.email}</div>
                    {l.listing_title && <div className="text-xs text-[#0F3D2E] mt-1 truncate">{l.listing_title}</div>}
                    <div className="flex gap-1 mt-2 flex-wrap">
                      {STAGES.filter((s) => s.key !== col.key).map((s) => (
                        <button
                          key={s.key}
                          onClick={(e) => { e.stopPropagation(); moveTo(l.id, s.key); }}
                          className="text-[10px] uppercase tracking-wider bg-gray-100 hover:bg-[#0F3D2E] hover:text-white px-2 py-0.5"
                          data-testid={`move-${l.id}-${s.key}`}
                        >
                          → {s.label}
                        </button>
                      ))}
                    </div>
                    <Link
                      to={`/admin/leads/${l.id}`}
                      onClick={(e) => e.stopPropagation()}
                      className="mt-2 inline-block text-[10px] uppercase tracking-[0.2em] text-[#0F3D2E] hover:underline"
                      data-testid={`lead-open-${l.id}`}
                    >
                      Open activity timeline →
                    </Link>
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {selected && (
        <div className="fixed inset-0 z-40 bg-black/50 flex items-center justify-end" onClick={() => setSelected(null)} data-testid="lead-drawer">
          <div className="w-full max-w-md h-full bg-white p-8 overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="text-xs tracking-[0.24em] uppercase text-gray-500 mb-1">Lead</div>
            <h2 className="font-serif text-3xl mb-6">{selected.name}</h2>
            <div className="space-y-3 text-sm mb-6">
              <Field label="Email" value={selected.email} />
              <Field label="Phone" value={selected.phone} />
              <Field label="Source" value={selected.source} />
              <Field label="Interest" value={selected.interest} />
              <Field label="Listing" value={selected.listing_title || "—"} />
              <Field label="Message" value={selected.message || "—"} />
              <Field label="Received" value={new Date(selected.created_at).toLocaleString()} />
              <Field label="Stage" value={selected.stage} />
            </div>
            <label className="block">
              <span className="text-xs uppercase tracking-wider text-gray-500 block mb-2">Notes</span>
              <textarea
                value={selected.notes || ""} onChange={(e) => setSelected({ ...selected, notes: e.target.value })}
                rows="5"
                className="w-full border border-gray-300 px-3 py-2"
                data-testid="lead-notes"
              />
            </label>
            <div className="flex gap-2 mt-4">
              <button onClick={saveNotes} className="bg-[#0F3D2E] text-white px-6 py-2 text-sm" data-testid="lead-save-notes">Save notes</button>
              <button onClick={() => setSelected(null)} className="border border-gray-300 px-6 py-2 text-sm">Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Field({ label, value }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-gray-500">{label}</div>
      <div className="text-gray-800">{value}</div>
    </div>
  );
}

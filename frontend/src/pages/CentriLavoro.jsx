import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, Trash2, Pencil, Truck, X } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { fmtEUR, fmtDate } from "@/lib/fe";
import { PageHeader } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NSelect } from "@/components/ui/nselect";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const GG = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
const NEW = { codice: "", descrizione: "", costo_orario: "", ore_giorno: 8, macchine: 1, giorni: [0, 1, 2, 3, 4], chiusure: [], esterno: false, fornitore_id: "", giorni_terzi: 5, costo_pezzo: "" };
const sel = "h-9 w-full rounded-md border border-slate-200 bg-white px-2 text-sm";

const Calendario = ({ f, setF }) => {
  const [g, setG] = useState("");
  const tog = (i) => setF({ ...f, giorni: f.giorni.includes(i) ? f.giorni.filter((x) => x !== i) : [...f.giorni, i].sort() });
  return (
    <div className="space-y-3" data-testid="centro-calendario">
      <div className="grid grid-cols-2 gap-3">
        <label className="text-xs text-slate-600">Ore lavorative al giorno<Input type="number" min={1} max={24} step="0.5" value={f.ore_giorno} onChange={(e) => setF({ ...f, ore_giorno: e.target.value })} data-testid="centro-ore" /></label>
        <label className="text-xs text-slate-600">Macchine / postazioni in parallelo<Input type="number" min={1} max={50} value={f.macchine} onChange={(e) => setF({ ...f, macchine: e.target.value })} data-testid="centro-macchine" /></label>
      </div>
      <div><div className="mb-1 text-xs text-slate-600">Giorni lavorativi</div><div className="flex flex-wrap gap-1">{GG.map((n, i) => <button key={n} type="button" onClick={() => tog(i)} className={`rounded-md border px-3 py-1 text-xs font-semibold ${f.giorni.includes(i) ? "border-blue-600 bg-blue-600 text-white" : "border-slate-200 text-slate-500"}`} data-testid={`centro-giorno-${i}`}>{n}</button>)}</div></div>
      <div><div className="mb-1 text-xs text-slate-600">Chiusure (ferie, festività, manutenzioni)</div>
        <div className="flex gap-2"><Input type="date" value={g} onChange={(e) => setG(e.target.value)} className="w-44" data-testid="centro-chiusura-data" /><Button size="sm" variant="outline" disabled={!g} onClick={() => { setF({ ...f, chiusure: [...new Set([...f.chiusure, g])].sort() }); setG(""); }} data-testid="centro-chiusura-add">Aggiungi</Button></div>
        <div className="mt-2 flex flex-wrap gap-1">{f.chiusure.map((d) => <span key={d} className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-xs">{fmtDate(d)}<button onClick={() => setF({ ...f, chiusure: f.chiusure.filter((x) => x !== d) })} data-testid={`centro-chiusura-del-${d}`}><X className="h-3 w-3" /></button></span>)}</div></div>
      <p className="text-xs text-slate-500">Capacità: {(Number(f.ore_giorno) || 0) * (Number(f.macchine) || 1)} ore per giorno lavorativo.</p>
    </div>
  );
};

const Terzi = ({ f, setF, forn }) => (
  <div className="grid grid-cols-2 gap-3" data-testid="centro-terzi">
    <label className="col-span-2 text-xs text-slate-600">Fornitore (terzista)<NSelect className={sel} value={f.fornitore_id} onChange={(e) => setF({ ...f, fornitore_id: e.target.value })} data-testid="centro-fornitore"><option value="">Scegli…</option>{forn.map((p) => <option key={p.id} value={p.id}>{p.denominazione}</option>)}</NSelect></label>
    <label className="text-xs text-slate-600">Giorni di lavorazione presso terzi<Input type="number" min={1} value={f.giorni_terzi} onChange={(e) => setF({ ...f, giorni_terzi: e.target.value })} data-testid="centro-giorni-terzi" /></label>
    <label className="text-xs text-slate-600">Costo standard per pezzo €<Input type="number" min={0} step="0.01" value={f.costo_pezzo} onChange={(e) => setF({ ...f, costo_pezzo: e.target.value })} data-testid="centro-costo-pezzo" /></label>
  </div>
);

export default function CentriLavoro() {
  const [rows, setRows] = useState([]);
  const [forn, setForn] = useState([]);
  const [f, setF] = useState(null);
  const load = () => api.get("/produzione/centri").then(({ data }) => setRows(data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); api.get("/parties", { params: { tipo: "fornitore" } }).then(({ data }) => setForn(data)).catch(() => {}); }, []);
  const save = async () => {
    const b = { ...f, costo_orario: Number(f.costo_orario) || 0, ore_giorno: Number(f.ore_giorno) || 8, macchine: parseInt(f.macchine, 10) || 1, giorni_terzi: parseInt(f.giorni_terzi, 10) || 0, costo_pezzo: Number(f.costo_pezzo) || 0 };
    ["id", "company_id", "fornitore"].forEach((k) => delete b[k]);
    try { f.id ? await api.put(`/produzione/centri/${f.id}`, b) : await api.post("/produzione/centri", b); toast.success("Centro salvato"); setF(null); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const del = async (x) => { if (!window.confirm(`Eliminare ${x.codice}?`)) return; try { await api.delete(`/produzione/centri/${x.id}`); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div data-testid="centri-page">
      <PageHeader eyebrow="Produzione" title="Centri di lavoro" subtitle="Reparti, macchine o terzisti: costo, turni e giorni lavorativi usati per costi e pianificazione a capacità">
        <Button onClick={() => setF({ ...NEW })} data-testid="centro-add-btn"><Plus className="mr-2 h-4 w-4" />Nuovo centro</Button>
      </PageHeader>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-sm" data-testid="centri-table">
          <thead className="bg-slate-50 text-left text-xs uppercase tracking-wider text-slate-500"><tr><th className="px-4 py-3">Codice</th><th className="px-4 py-3">Descrizione</th><th className="px-4 py-3">Calendario</th><th className="px-4 py-3 text-right">Costo</th><th /></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {!rows.length && <tr><td colSpan={5} className="px-4 py-10 text-center text-slate-500">Nessun centro di lavoro</td></tr>}
            {rows.map((x) => (
              <tr key={x.id} data-testid={`centro-row-${x.id}`}>
                <td className="px-4 py-3 mono text-xs font-semibold">{x.codice}</td>
                <td className="px-4 py-3">{x.descrizione}{x.esterno && <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-violet-100 px-2 py-0.5 text-xs font-semibold text-violet-800"><Truck className="h-3 w-3" />terzista {x.fornitore}</span>}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{x.esterno ? `${x.giorni_terzi || 0} giorni presso terzi` : `${String(x.ore_giorno ?? 8).replace(".", ",")} h × ${x.macchine ?? 1} · ${(x.giorni ?? [0, 1, 2, 3, 4]).map((i) => GG[i]).join(" ")}${x.chiusure?.length ? ` · ${x.chiusure.length} chiusure` : ""}`}</td>
                <td className="px-4 py-3 text-right" data-testid={`centro-costo-${x.id}`}>{x.esterno ? `${fmtEUR(x.costo_pezzo || 0)}/pz` : `${fmtEUR(x.costo_orario || 0)}/h`}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right"><Button size="sm" variant="outline" onClick={() => setF({ ...NEW, ...x, giorni: x.giorni ?? NEW.giorni, chiusure: x.chiusure ?? [] })} data-testid={`centro-edit-${x.id}`}><Pencil className="h-3.5 w-3.5" /></Button> <Button size="sm" variant="outline" className="text-rose-600" onClick={() => del(x)} data-testid={`centro-del-${x.id}`}><Trash2 className="h-3.5 w-3.5" /></Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Dialog open={!!f} onOpenChange={(v) => !v && setF(null)}>
        <DialogContent className="bg-white sm:max-w-xl" data-testid="centro-dialog">
          <DialogHeader><DialogTitle>{f?.id ? `Centro ${f.codice}` : "Nuovo centro di lavoro"}</DialogTitle></DialogHeader>
          {f && <div className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              <label className="text-xs text-slate-600">Codice<Input value={f.codice} placeholder="es. TOR01" onChange={(e) => setF({ ...f, codice: e.target.value })} data-testid="centro-new-codice" /></label>
              <label className="col-span-2 text-xs text-slate-600">Descrizione<Input value={f.descrizione} placeholder="es. Tornio CNC" onChange={(e) => setF({ ...f, descrizione: e.target.value })} data-testid="centro-new-descrizione" /></label>
            </div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.esterno} onChange={(e) => setF({ ...f, esterno: e.target.checked })} data-testid="centro-esterno" />Lavorazione presso terzi (conto lavoro)</label>
            {f.esterno ? <Terzi f={f} setF={setF} forn={forn} /> : <>
              <label className="block text-xs text-slate-600">Costo orario €<Input type="number" min={0} step="0.01" value={f.costo_orario} onChange={(e) => setF({ ...f, costo_orario: e.target.value })} data-testid="centro-new-costo" /></label>
              <Calendario f={f} setF={setF} /></>}
          </div>}
          <DialogFooter><Button variant="outline" onClick={() => setF(null)}>Annulla</Button><Button onClick={save} disabled={!f?.codice || !f?.descrizione} data-testid="centro-save">Salva</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

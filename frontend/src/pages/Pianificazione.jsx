import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { CalendarRange, ChevronLeft, ChevronRight, Lock, Unlock, AlertTriangle, Play } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { fmtDate } from "@/lib/fe";
import { PageHeader } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { ModoSwitch } from "@/components/ModoSwitch";

const COL = ["bg-blue-500", "bg-emerald-500", "bg-amber-500", "bg-violet-500", "bg-cyan-500", "bg-rose-500", "bg-lime-600", "bg-fuchsia-500"];
const add = (d, n) => { const x = new Date(`${d}T12:00:00`); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
const today = () => new Date().toISOString().slice(0, 10);
const dd = (g) => { const x = new Date(`${g}T12:00:00`); return { n: x.getDate(), w: "DLMMGVS"[x.getDay()], we: [0, 6].includes(x.getDay()) }; };
const W = 34;

const Testata = ({ giorni, label = "Ordine" }) => (
  <div className="flex border-b border-slate-200 bg-slate-50 text-[10px] text-slate-500">
    <div className="sticky left-0 z-10 w-64 shrink-0 bg-slate-50 px-3 py-1 font-semibold uppercase tracking-wider">{label}</div>
    {giorni.map((g) => { const x = dd(g); return <div key={g} style={{ width: W }} className={`shrink-0 py-1 text-center ${x.we ? "bg-slate-100" : ""} ${g === today() ? "font-bold text-blue-700" : ""}`}>{x.w}<br />{x.n}</div>; })}
  </div>
);

const RigaOp = ({ o, giorni, colori, onDrop, onSblocca }) => {
  const cella = (g) => o.fasi.filter((f) => f.inizio && f.inizio <= g && g <= f.fine);
  return (
    <div className="flex border-b border-slate-100 hover:bg-slate-50/60" data-testid={`gantt-row-${o.id}`}>
      <div className="sticky left-0 z-10 w-64 shrink-0 bg-white px-3 py-1.5 text-xs">
        <div className="flex items-center gap-1 font-semibold"><span className="mono">{o.numero_display}</span>{o.bloccato && <button title="Data fissata a mano: clicca per sbloccare" onClick={() => onSblocca(o)} data-testid={`gantt-sblocca-${o.id}`}><Lock className="h-3 w-3 text-slate-500" /></button>}{o.in_ritardo && <AlertTriangle className="h-3 w-3 text-rose-600" data-testid={`gantt-ritardo-${o.id}`} />}</div>
        <div className="truncate text-slate-600">{o.codice} · {o.prodotta}/{o.quantita}</div>
        <div className="text-[10px] text-slate-500">{o.data_inizio ? `${fmtDate(o.data_inizio)} → ${fmtDate(o.data_fine)}` : "da pianificare"}{o.data_consegna ? ` · consegna ${fmtDate(o.data_consegna)}` : ""}</div>
      </div>
      {giorni.map((g) => {
        const fs = cella(g); const x = dd(g);
        return (
          <div key={g} style={{ width: W }} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); if (e.dataTransfer.getData("text/plain") === o.id) onDrop(o, g); }}
            className={`relative shrink-0 border-l border-slate-100 ${x.we ? "bg-slate-50" : ""} ${g === o.data_consegna ? "border-r-2 border-r-rose-400" : ""}`} data-testid={`gantt-cell-${o.id}-${g}`}>
            {fs.length > 0 && <div draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", o.id)} title={fs.map((f) => `${f.descrizione} · ${f.centro}`).join("\n")}
              className="absolute inset-x-0 top-3 flex h-6 cursor-grab flex-col overflow-hidden rounded-sm">
              {fs.map((f) => <div key={f.idx} className={`flex-1 ${f.esterno ? "bg-[repeating-linear-gradient(45deg,#8b5cf6,#8b5cf6_3px,#c4b5fd_3px,#c4b5fd_6px)]" : colori[f.centro_id]} ${f.stato === "completata" ? "opacity-40" : ""}`} />)}
            </div>}
          </div>
        );
      })}
    </div>
  );
};

const Carico = ({ centri, giorni }) => (
  <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm" data-testid="carico-centri">
    <div className="min-w-max"><Testata giorni={giorni} label="Centro" />
      {centri.map((c) => (
        <div key={c.id} className="flex border-b border-slate-100" data-testid={`carico-row-${c.id}`}>
          <div className="sticky left-0 z-10 w-64 shrink-0 bg-white px-3 py-2 text-xs"><span className="mono font-semibold">{c.codice}</span> {c.descrizione}{c.esterno && <div className="text-[10px] text-violet-700">terzista {c.fornitore}</div>}</div>
          {giorni.map((g) => {
            const x = c.giorni[g]; const p = x.capacita ? Math.round((x.carico / x.capacita) * 100) : null;
            const bg = c.esterno ? (x.terzi ? "bg-violet-200" : "") : p === null ? "bg-slate-100" : p > 100 ? "bg-rose-500 text-white" : p >= 85 ? "bg-amber-300" : p > 0 ? "bg-emerald-200" : "";
            return <div key={g} style={{ width: W }} title={c.esterno ? `${x.terzi || 0} fasi presso terzi` : `${Math.round(x.carico / 6) / 10} h su ${x.capacita / 60} h`} className={`shrink-0 border-l border-slate-100 py-2 text-center text-[10px] ${bg}`}>{c.esterno ? (x.terzi || "") : p ? `${p}%` : ""}</div>;
          })}
        </div>
      ))}
      {!centri.length && <p className="px-4 py-6 text-center text-sm text-slate-500">Nessun centro di lavoro</p>}
    </div>
  </div>
);

export default function Pianificazione() {
  const [da, setDa] = useState(today());
  const [d, setD] = useState(null);
  const [modo, setModo] = useState("avanti");
  const [tab, setTab] = useState("gantt");
  const load = (x = da) => api.get("/produzione/pianificazione", { params: { da: x, giorni: 35 } }).then(({ data }) => { setD(data); setModo(data.modo); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const colori = useMemo(() => Object.fromEntries((d?.centri || []).map((c, i) => [c.id, COL[i % COL.length]])), [d]);
  const calcola = async () => { try { const { data } = await api.post("/produzione/pianificazione/calcola", { modo }); toast.success(`${data.ordini} ordini pianificati${data.in_ritardo ? ` · ${data.in_ritardo} in ritardo` : ""}`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const sposta = async (o, g) => { try { await api.post(`/produzione/pianificazione/ordini/${o.id}/sposta`, { data_inizio: g }); toast.success(`${o.numero_display} spostato al ${fmtDate(g)} (data fissata)`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const sblocca = async (o) => { try { await api.post(`/produzione/pianificazione/ordini/${o.id}/sblocca`); toast.success("Data sbloccata: verrà ricalcolata"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const vai = (n) => { const x = add(da, n); setDa(x); load(x); };
  return (
    <div data-testid="pianificazione-page">
      <PageHeader eyebrow="Produzione" title="Pianificazione e carico centri" subtitle="Schedulazione a capacità finita sui turni dei centri: trascina un ordine sul giorno di inizio voluto per fissarlo">
        <ModoSwitch modo={modo} onChange={setModo} />
        <Button onClick={calcola} data-testid="pian-calcola"><Play className="mr-2 h-4 w-4" />Ricalcola pianificazione</Button>
      </PageHeader>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs font-semibold">{[["gantt", "Gantt ordini"], ["carico", "Carico centri"]].map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`rounded-md px-3 py-1.5 ${tab === k ? "bg-blue-600 text-white" : "text-slate-600"}`} data-testid={`pian-tab-${k}`}>{l}</button>)}</div>
        <Button size="sm" variant="outline" onClick={() => vai(-7)} data-testid="pian-prev"><ChevronLeft className="h-4 w-4" /></Button>
        <Button size="sm" variant="outline" onClick={() => { setDa(today()); load(today()); }} data-testid="pian-oggi"><CalendarRange className="mr-1 h-4 w-4" />Oggi</Button>
        <Button size="sm" variant="outline" onClick={() => vai(7)} data-testid="pian-next"><ChevronRight className="h-4 w-4" /></Button>
        {d && <span className="text-xs text-slate-500" data-testid="pian-info">{d.ordini.length} ordini aperti{d.da_pianificare ? ` · ${d.da_pianificare} da pianificare` : ""}{d.calcolata_at ? ` · calcolata ${new Date(d.calcolata_at).toLocaleString("it-IT")}` : ""}</span>}
      </div>
      {!d ? <p className="text-sm text-slate-500">Caricamento…</p> : tab === "carico" ? <Carico centri={d.centri} giorni={d.giorni} /> : (
        <>
          <div className="mb-2 flex flex-wrap gap-3 text-xs">{d.centri.map((c) => <span key={c.id} className="inline-flex items-center gap-1"><span className={`h-3 w-3 rounded-sm ${c.esterno ? "bg-violet-400" : colori[c.id]}`} />{c.codice}</span>)}</div>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm" data-testid="gantt">
            <div className="min-w-max"><Testata giorni={d.giorni} />
              {d.ordini.map((o) => <RigaOp key={o.id} o={o} giorni={d.giorni} colori={colori} onDrop={sposta} onSblocca={sblocca} />)}
              {!d.ordini.length && <p className="px-4 py-10 text-center text-sm text-slate-500" data-testid="gantt-empty">Nessun ordine di produzione aperto</p>}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

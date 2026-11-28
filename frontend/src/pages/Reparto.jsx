import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Play, CheckCircle2, Truck, Printer, PackageCheck, AlertTriangle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { fmtDate, fmtEUR } from "@/lib/fe";
import { PageHeader } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NSelect } from "@/components/ui/nselect";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const today = () => new Date().toISOString().slice(0, 10);
const STATO = { da_fare: ["Da fare", "bg-slate-100 text-slate-700"], in_lavorazione: ["In lavorazione", "bg-amber-100 text-amber-800"], sospesa: ["Sospesa", "bg-blue-100 text-blue-800"], presso_terzi: ["Presso terzi", "bg-violet-100 text-violet-800"] };
const pdf = async (url) => {
  const w = window.open("", "_blank");
  try { const { data } = await api.get(url, { responseType: "blob" }); const u = URL.createObjectURL(new Blob([data], { type: "application/pdf" })); if (w) w.location.href = u; setTimeout(() => URL.revokeObjectURL(u), 60000); } catch (e) { if (w) w.close(); toast.error(errMsg(e)); }
};

const Form = ({ title, fields, init, onSend, onClose, testId }) => {
  const [f, setF] = useState(init);
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="bg-white sm:max-w-lg" data-testid={testId}>
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-3">
          {fields.map(([k, l, type]) => type === "check" ? <label key={k} className="col-span-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={!!f[k]} onChange={(e) => setF({ ...f, [k]: e.target.checked })} data-testid={`${testId}-${k}`} />{l}</label>
            : <label key={k} className={`text-xs text-slate-600 ${type === "text" ? "col-span-2" : ""}`}>{l}<Input type={type} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`${testId}-${k}`} /></label>)}
        </div>
        <DialogFooter><Button variant="outline" onClick={onClose}>Annulla</Button><Button onClick={() => onSend(f)} data-testid={`${testId}-conferma`}>Conferma</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

const num = (x) => (x === "" || x === null || x === undefined ? undefined : Number(x));

const CardFase = ({ x, act }) => (
  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm" data-testid={`fase-card-${x.op_id}-${x.idx}`}>
    <div className="flex items-start justify-between gap-2">
      <div><div className="mono text-xs font-semibold">{x.numero_display} · fase {(x.idx + 1) * 10}</div><div className="font-semibold">{x.fase}</div><div className="text-xs text-slate-600">{x.codice} {x.descrizione}</div></div>
      <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATO[x.stato]?.[1] || ""}`} data-testid={`fase-stato-${x.op_id}-${x.idx}`}>{STATO[x.stato]?.[0] || x.stato}</span>
    </div>
    <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
      <div><div className="text-slate-500">Buoni</div><b data-testid={`fase-buoni-${x.op_id}-${x.idx}`}>{x.buoni} / {x.quantita}</b></div>
      <div><div className="text-slate-500">Scarti</div><b>{x.scarti}</b></div>
      <div><div className="text-slate-500">{x.esterno ? "Inviati" : "Minuti"}</div><b>{x.esterno ? x.terzi_inviati : `${x.minuti_effettivi} / ${x.minuti_previsti}`}</b></div>
    </div>
    <div className="mt-1 text-[11px] text-slate-500">{x.centro}{x.esterno && ` · ${x.fornitore}`}{x.inizio_prev && ` · previsto ${fmtDate(x.inizio_prev)}→${fmtDate(x.fine_prev)}`}{x.data_consegna && ` · consegna ${fmtDate(x.data_consegna)}`}{x.operatore && ` · ${x.operatore}`}</div>
    {x.fase_precedente_aperta && <div className="mt-1 flex items-center gap-1 text-[11px] text-amber-700"><AlertTriangle className="h-3 w-3" />Fase precedente aperta: {x.fase_precedente_aperta}</div>}
    <div className="mt-3 flex gap-2">
      {x.esterno ? x.terzi_inviati < x.quantita && <Button size="sm" onClick={() => act("terzi", x)} data-testid={`fase-terzi-${x.op_id}-${x.idx}`}><Truck className="mr-1 h-3.5 w-3.5" />Invia a terzista</Button> : <>
        {x.stato !== "in_lavorazione" && <Button size="sm" variant="outline" onClick={() => act("inizia", x)} data-testid={`fase-inizia-${x.op_id}-${x.idx}`}><Play className="mr-1 h-3.5 w-3.5" />Inizia</Button>}
        <Button size="sm" onClick={() => act("dichiara", x)} data-testid={`fase-dichiara-${x.op_id}-${x.idx}`}><CheckCircle2 className="mr-1 h-3.5 w-3.5" />Dichiara</Button></>}
    </div>
  </div>
);

const ContoLavoro = ({ rows, onRientro }) => (
  <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
    <table className="w-full text-sm" data-testid="cl-table">
      <thead className="bg-slate-50 text-left text-xs uppercase tracking-wider text-slate-500"><tr><th className="px-4 py-2">Documento</th><th className="px-4 py-2">Terzista</th><th className="px-4 py-2">Lavorazione</th><th className="px-4 py-2 text-right">Inviati / rientrati</th><th className="px-4 py-2 text-right">Costo</th><th /></tr></thead>
      <tbody className="divide-y divide-slate-100">
        {!rows.length && <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500" data-testid="cl-empty">Nessun invio a terzisti</td></tr>}
        {rows.map((d) => <tr key={d.id} data-testid={`cl-row-${d.id}`}>
          <td className="px-4 py-2"><div className="mono text-xs font-semibold">{d.numero_display}</div><div className="text-xs text-slate-500">{fmtDate(d.data)}</div></td>
          <td className="px-4 py-2">{d.fornitore.denominazione}</td>
          <td className="px-4 py-2 text-xs">{d.fase} · {d.codice} · {d.op_numero}</td>
          <td className="px-4 py-2 text-right" data-testid={`cl-rientrata-${d.id}`}>{d.quantita} / {d.rientrata}</td>
          <td className="px-4 py-2 text-right">{fmtEUR(d.rientri.reduce((s, r) => s + (r.costo || 0), 0))}</td>
          <td className="whitespace-nowrap px-4 py-2 text-right"><Button size="sm" variant="outline" className="mr-1" onClick={() => pdf(`/produzione/reparto/conto-lavoro/${d.id}/pdf`)} data-testid={`cl-pdf-${d.id}`}><Printer className="h-3.5 w-3.5" /></Button>
            {d.status === "aperto" && <Button size="sm" onClick={() => onRientro(d)} data-testid={`cl-rientro-${d.id}`}><PackageCheck className="mr-1 h-3.5 w-3.5" />Rientro</Button>}</td>
        </tr>)}
      </tbody>
    </table>
  </div>
);

export default function Reparto() {
  const [centri, setCentri] = useState([]);
  const [centro, setCentro] = useState("");
  const [fasi, setFasi] = useState(null);
  const [cl, setCl] = useState([]);
  const [dlg, setDlg] = useState(null);
  const load = (c = centro) => {
    api.get("/produzione/reparto/fasi", { params: c ? { centro_id: c } : {} }).then(({ data }) => setFasi(data)).catch((e) => toast.error(errMsg(e)));
    api.get("/produzione/reparto/conto-lavoro").then(({ data }) => setCl(data)).catch(() => {});
  };
  useEffect(() => { load(); api.get("/produzione/centri").then(({ data }) => setCentri(data)).catch(() => {}); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const call = async (url, body, msg) => { try { await api.post(url, body); toast.success(msg); setDlg(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  const base = (x) => `/produzione/reparto/ordini/${x.op_id}/fasi/${x.idx}`;
  const act = (k, x) => (k === "inizia" ? call(`${base(x)}/inizia`, {}, "Fase avviata") : setDlg({ k, x }));
  const d = dlg;
  return (
    <div data-testid="reparto-page">
      <PageHeader eyebrow="Produzione" title="Avanzamento reparto" subtitle="Inizio e fine fase, pezzi buoni e scarti per operatore; lavorazioni presso terzi con documento di conto lavoro e rientro">
        <NSelect className="h-9 rounded-md border border-slate-200 bg-white px-2 text-sm" value={centro} onChange={(e) => { setCentro(e.target.value); load(e.target.value); }} data-testid="reparto-centro"><option value="">Tutti i centri</option>{centri.map((c) => <option key={c.id} value={c.id}>{c.codice} · {c.descrizione}</option>)}</NSelect>
      </PageHeader>
      <div className="mb-8 grid gap-4 md:grid-cols-2 xl:grid-cols-3" data-testid="reparto-fasi">
        {fasi?.length === 0 && <p className="col-span-full rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500" data-testid="reparto-empty">Nessuna fase da lavorare: lancia gli ordini di produzione</p>}
        {fasi?.map((x) => <CardFase key={`${x.op_id}-${x.idx}`} x={x} act={act} />)}
      </div>
      <h3 className="mb-3 flex items-center gap-2 font-semibold"><Truck className="h-4 w-4 text-violet-600" />Conto lavoro presso terzi</h3>
      <ContoLavoro rows={cl} onRientro={(c) => setDlg({ k: "rientro", c })} />
      {d?.k === "dichiara" && <Form testId="dichiara" title={`Dichiara ${d.x.fase} · ${d.x.numero_display}`} onClose={() => setDlg(null)}
        init={{ data: today(), buoni: "", scarti: "", minuti: "", operatore: d.x.operatore || "", completa: false }}
        fields={[["data", "Data", "date"], ["minuti", d.x.avviata_at ? "Minuti (vuoto = da inizio fase)" : "Minuti lavorati", "number"], ["buoni", "Pezzi buoni", "number"], ["scarti", "Scarti", "number"], ["operatore", "Operatore", "text"], ["completa", "Fase completata", "check"]]}
        onSend={(f) => call(`${base(d.x)}/dichiara`, { ...f, buoni: num(f.buoni) || 0, scarti: num(f.scarti) || 0, minuti: num(f.minuti) }, "Avanzamento registrato")} />}
      {d?.k === "terzi" && <Form testId="terzi" title={`Invia a ${d.x.fornitore} · ${d.x.fase}`} onClose={() => setDlg(null)}
        init={{ data: today(), quantita: Math.max(d.x.quantita - d.x.terzi_inviati, 0), note: "" }} fields={[["data", "Data DDT", "date"], ["quantita", "Quantità inviata", "number"], ["note", "Note", "text"]]}
        onSend={(f) => call(`${base(d.x)}/terzi`, { ...f, quantita: num(f.quantita) }, "Documento di conto lavoro creato")} />}
      {d?.k === "rientro" && <Form testId="rientro" title={`Rientro ${d.c.numero_display} · ${d.c.fornitore.denominazione}`} onClose={() => setDlg(null)}
        init={{ data: today(), buoni: d.c.quantita - d.c.rientrata, scarti: "", costo_unitario: d.c.costo_pezzo || "", documento: "" }}
        fields={[["data", "Data", "date"], ["documento", "DDT del terzista", "text"], ["buoni", "Pezzi buoni", "number"], ["scarti", "Scarti", "number"], ["costo_unitario", "Costo per pezzo €", "number"]]}
        onSend={(f) => call(`/produzione/reparto/conto-lavoro/${d.c.id}/rientro`, { ...f, buoni: num(f.buoni) || 0, scarti: num(f.scarti) || 0, costo_unitario: num(f.costo_unitario) || 0 }, "Rientro registrato")} />}
    </div>
  );
}

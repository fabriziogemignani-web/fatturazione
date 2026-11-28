import { Fragment, useEffect, useState } from "react";
import { toast } from "sonner";
import { Factory, ShoppingCart, RefreshCw, AlertTriangle, ChevronDown, ChevronRight } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { fmtDate } from "@/lib/fe";
import { PageHeader } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { OrdineDialog } from "@/components/OrdineDialog";
import { ModoSwitch } from "@/components/ModoSwitch";

const today = () => new Date().toISOString().slice(0, 10);
const TIPI = { giacenza: "Giacenza", ordine_cliente: "Ordine cliente", ordine_fornitore: "Ordine fornitore", ordine_produzione: "Ordine produzione", impegno_produzione: "Impegno produzione", fabbisogno_dipendente: "Fabbisogno da distinta", proposta_produzione: "Proposta produzione", proposta_acquisto: "Proposta acquisto" };
const Rit = ({ on }) => (on ? <span className="ml-1 inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-semibold text-rose-700"><AlertTriangle className="h-3 w-3" />in ritardo</span> : null);
const th = "px-3 py-2";

const Produrre = ({ rows }) => (
  <table className="w-full text-sm" data-testid="mrp-produrre">
    <thead className="bg-slate-50 text-left text-xs uppercase tracking-wider text-slate-500"><tr><th className={th}>Articolo</th><th className={`${th} text-right`}>Quantità</th><th className={th}>Serve il</th><th className={th}>Inizio</th><th className={th}>Fine</th><th className={th}>Motivo</th></tr></thead>
    <tbody className="divide-y divide-slate-100">
      {!rows.length && <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">Nulla da produrre</td></tr>}
      {rows.map((r, i) => <tr key={i} data-testid={`mrp-produrre-row-${i}`}><td className={th}><span className="mono text-xs">{r.codice}</span> {r.descrizione}<div className="text-xs text-slate-500">livello {r.livello} · {r.lead_time} gg lav.</div></td><td className={`${th} text-right font-semibold`}>{r.quantita} {r.unita_misura}</td><td className={th}>{fmtDate(r.data_fabbisogno)}</td><td className={th}>{fmtDate(r.data_inizio)}</td><td className={th}>{fmtDate(r.data_fine)}<Rit on={r.in_ritardo} /></td><td className={`${th} text-xs`}>{r.rif}</td></tr>)}
    </tbody>
  </table>
);

const Gruppo = ({ g, i, onOrdina }) => (
  <div className="border-t border-slate-100" data-testid={`mrp-gruppo-${i}`}>
    <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50/60 px-4 py-2">
      <div className="text-sm font-semibold">{g.fornitore || "Senza fornitore abituale"} <span className="text-xs font-normal text-slate-500">· ordinare entro {fmtDate(g.data_ordine)} · consegna {fmtDate(g.data_consegna)}</span><Rit on={g.in_ritardo} /></div>
      <Button size="sm" variant="outline" onClick={() => onOrdina(g)} data-testid={`mrp-ordina-${i}`}><ShoppingCart className="mr-1 h-3.5 w-3.5" />Crea ordine fornitore</Button>
    </div>
    <table className="w-full text-sm"><tbody className="divide-y divide-slate-100">
      {g.lines.map((r, j) => <tr key={j}><td className={th}><span className="mono text-xs">{r.codice}</span> {r.descrizione}</td><td className={`${th} text-right font-semibold`}>{r.quantita} {r.unita_misura}</td><td className={`${th} text-xs`}>serve il {fmtDate(r.data_fabbisogno)} · ordina il {fmtDate(r.data_ordine)} · arriva {fmtDate(r.data_consegna)}<Rit on={r.in_ritardo} /></td><td className={`${th} text-xs text-slate-500`}>{r.rif}</td></tr>)}
    </tbody></table>
  </div>
);

const Dettaglio = ({ det }) => {
  const [open, setOpen] = useState({});
  const ids = Object.keys(det);
  if (!ids.length) return <p className="px-4 py-6 text-center text-sm text-slate-500">Nessun movimento previsto</p>;
  return (
    <table className="w-full text-sm" data-testid="mrp-dettaglio">
      <tbody className="divide-y divide-slate-100">
        {ids.map((id) => { const a = det[id]; return (
          <Fragment key={id}>
            <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen({ ...open, [id]: !open[id] })} data-testid={`mrp-det-${id}`}><td className={th}>{open[id] ? <ChevronDown className="inline h-4 w-4" /> : <ChevronRight className="inline h-4 w-4" />} <span className="mono text-xs">{a.codice}</span> {a.descrizione}</td><td className={`${th} text-right text-xs text-slate-500`}>scorta min. {a.scorta_minima} · {a.righe.length - 1} movimenti</td></tr>
            {open[id] && a.righe.map((r, j) => <tr key={j} className={`text-xs ${r.tipo.startsWith("proposta") ? "bg-blue-50/60 font-semibold" : ""}`}><td className="py-1 pl-10">{fmtDate(r.data)} · {TIPI[r.tipo] || r.tipo} · {r.rif}</td><td className={`py-1 pr-3 text-right ${r.saldo < a.scorta_minima ? "text-rose-700" : ""}`}>{r.quantita > 0 ? "+" : ""}{r.quantita} → saldo {r.saldo}</td></tr>)}
          </Fragment>); })}
      </tbody>
    </table>
  );
};

const Box = ({ icon: I, title, children, action }) => (
  <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
    <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3"><h3 className="flex items-center gap-2 font-semibold"><I className="h-4 w-4 text-blue-600" />{title}</h3>{action}</div>
    {children}
  </div>
);

export default function Mrp() {
  const [d, setD] = useState(null);
  const [modo, setModo] = useState("avanti");
  const [bozza, setBozza] = useState(null);
  const load = (m = modo) => { setD(null); api.get("/produzione/mrp", { params: { modo: m } }).then(({ data }) => setD(data)).catch((e) => toast.error(errMsg(e))); };
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const genera = async () => {
    try {
      const { data } = await api.post("/produzione/ordini/genera", { righe: d.produrre.map((r) => ({ article_id: r.article_id, quantita: r.quantita, data: today(), data_consegna: r.data_fabbisogno, note: `Proposta MRP · ${r.rif}`.slice(0, 500) })) });
      await api.post("/produzione/pianificazione/calcola", { modo });
      toast.success(`${data.length} ordini di produzione creati e pianificati`); load();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const ordina = (g) => setBozza({ party_id: g.party_id, data_consegna: g.data_consegna, note: "Proposta MRP", lines: g.lines.map(({ article_id, codice, descrizione, quantita, unita_misura, aliquota, natura, prezzo_unitario }) => ({ article_id, codice, descrizione, quantita, unita_misura, aliquota, natura, prezzo_unitario, sconto: "" })) });
  return (
    <div data-testid="mrp-page">
      <PageHeader eyebrow="Produzione" title="Fabbisogno materiali (MRP)" subtitle="Ordini clienti, ordini fornitori, produzione in corso e scorte minime nel tempo: proposte di produzione e d'acquisto con date, lotti e tempi di approvvigionamento">
        <ModoSwitch modo={modo} onChange={(m) => { setModo(m); load(m); }} />
        <Button variant="outline" onClick={() => load()} data-testid="mrp-ricalcola"><RefreshCw className="mr-2 h-4 w-4" />Ricalcola</Button>
      </PageHeader>
      {!d ? <p className="text-sm text-slate-500">Calcolo in corso…</p> : (
        <div className="space-y-6">
          <Box icon={Factory} title={`Da produrre (${d.produrre.length})`} action={<Button size="sm" onClick={genera} disabled={!d.produrre.length} data-testid="mrp-genera-op">Crea ordini di produzione</Button>}><Produrre rows={d.produrre} /></Box>
          <Box icon={ShoppingCart} title={`Proposte d'acquisto (${d.acquistare.reduce((s, g) => s + g.lines.length, 0)})`}>
            {!d.acquistare.length && <p className="px-4 py-6 text-center text-sm text-slate-500" data-testid="mrp-acquistare-empty">Nulla da acquistare</p>}
            <div data-testid="mrp-acquistare">{d.acquistare.map((g, i) => <Gruppo key={g.chiave} g={g} i={i} onOrdina={ordina} />)}</div>
          </Box>
          <Box icon={RefreshCw} title="Disponibilità nel tempo per articolo"><Dettaglio det={d.dettaglio} /></Box>
        </div>
      )}
      <OrdineDialog tipo="fornitore" bozza={bozza} open={!!bozza} onOpenChange={(v) => !v && setBozza(null)} onSaved={() => { setBozza(null); load(); }} />
    </div>
  );
}

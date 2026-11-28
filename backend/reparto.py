import asyncio
import uuid
from datetime import date, datetime, timezone
from io import BytesIO
from typing import Optional
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from estratto import itd
from produzione import LOCKS, ricalcola_fase

DATE_RX = r"^\d{4}-\d{2}-\d{2}$"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class IniziaIn(BaseModel):
    operatore: Optional[str] = Field(default="", max_length=80)


class DichiaraIn(BaseModel):
    data: str = Field(pattern=DATE_RX)
    buoni: float = Field(default=0, ge=0, le=1_000_000)
    scarti: float = Field(default=0, ge=0, le=1_000_000)
    minuti: Optional[float] = Field(default=None, ge=0, le=100_000)
    operatore: Optional[str] = Field(default="", max_length=80)
    note: Optional[str] = Field(default="", max_length=200)
    completa: bool = False


class TerziIn(BaseModel):
    data: str = Field(pattern=DATE_RX)
    quantita: float = Field(gt=0, le=1_000_000)
    note: Optional[str] = Field(default="", max_length=500)


class RientroIn(BaseModel):
    data: str = Field(pattern=DATE_RX)
    buoni: float = Field(default=0, ge=0, le=1_000_000)
    scarti: float = Field(default=0, ge=0, le=1_000_000)
    costo_unitario: float = Field(default=0, ge=0, le=1_000_000)
    documento: Optional[str] = Field(default="", max_length=40)


def _pdf(comp: dict, d: dict) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm, title=f"Conto lavoro {d['numero_display']}")
    ss = getSampleStyleSheet()
    sm = ParagraphStyle("sm", parent=ss["Normal"], fontSize=9, leading=12)
    e = lambda s: escape(str(s or ""))  # noqa: E731
    n = lambda x: f"{round(float(x or 0), 4):g}".replace(".", ",")  # noqa: E731
    f = d["fornitore"]
    head = Table([[Paragraph(f"<font size=7 color='#64748b'>MITTENTE</font><br/><b>{e(comp.get('denominazione'))}</b><br/>{e(comp.get('indirizzo'))}<br/>{e(comp.get('cap'))} {e(comp.get('comune'))} {e(comp.get('provincia'))}<br/>P.IVA {e(comp.get('partita_iva'))}", sm),
                   Paragraph(f"<font size=7 color='#64748b'>DESTINATARIO (TERZISTA)</font><br/><b>{e(f.get('denominazione'))}</b><br/>{e(f.get('indirizzo'))}<br/>{e(f.get('cap'))} {e(f.get('comune'))} {e(f.get('provincia'))}<br/>P.IVA {e(f.get('partita_iva'))}", sm)],
                  [Paragraph(f"<b>DOCUMENTO DI TRASPORTO</b><br/>N. <b>{e(d['numero_display'])}</b> del <b>{itd(d['data'])}</b>", sm),
                   Paragraph("<font size=7 color='#64748b'>CAUSALE DEL TRASPORTO</font><br/><b>Conto lavorazione</b>", sm)]], colWidths=[91 * mm, 91 * mm])
    head.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#0f172a")), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    rows = [["Codice", "Descrizione", "U.M.", "Quantità"], [d["codice"], Paragraph(f"{e(d['descrizione'])}<br/><font size=8>Lavorazione: {e(d['fase'])} · rif. {e(d['op_numero'])}</font>", sm), d.get("unita_misura") or "", n(d["quantita"])]]
    tb = Table(rows, colWidths=[30 * mm, 112 * mm, 15 * mm, 25 * mm])
    tb.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")), ("FONTSIZE", (0, 0), (-1, -1), 9), ("ALIGN", (3, 0), (3, -1), "RIGHT")]))
    story = [head, Spacer(1, 6 * mm), tb]
    if d.get("note"):
        story += [Spacer(1, 3 * mm), Paragraph(f"Note: {e(d['note'])}", sm)]
    if d.get("rientri"):
        story += [Spacer(1, 5 * mm), Paragraph("<b>Rientri registrati</b>", sm)]
        story += [Paragraph(f"{itd(x['data'])} · buoni {n(x['buoni'])} · scarti {n(x['scarti'])}{' · doc. ' + e(x['documento']) if x.get('documento') else ''}", sm) for x in d["rientri"]]
    firme = Table([["Firma mittente", "Firma vettore", "Firma destinatario"], ["", "", ""]], colWidths=[60 * mm] * 3, rowHeights=[6 * mm, 16 * mm])
    firme.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    story += [Spacer(1, 10 * mm), firme]
    doc.build(story)
    return buf.getvalue()


def build(db, tenant, deps) -> APIRouter:
    r = APIRouter(prefix="/api/produzione/reparto")
    ferr = deps["ferr"]

    class _L:
        def setdefault(self, cid, _):
            return LOCKS.setdefault(f"t-{cid}", asyncio.Lock())
    locks = _L()

    async def _fase(cid, oid, idx, aperto=True):
        o = await db.ordini_produzione.find_one({"id": oid, "company_id": cid}, {"_id": 0})
        if not o:
            raise HTTPException(404, "Ordine di produzione non trovato")
        if aperto and o["status"] not in ("lanciato", "in_corso"):
            raise HTTPException(400, "Lancia l'ordine prima di avanzare le fasi" if o["status"] == "pianificato" else "Ordine gi\u00e0 completato o chiuso")
        if not 0 <= idx < len(o["fasi"]):
            raise HTTPException(404, "Fase non trovata")
        return o, o["fasi"][idx]

    async def _aggiorna(o, idx, f, regs, stato, extra=None):
        tot = ricalcola_fase(regs)
        if stato != "completata" and tot["buoni"] >= o["quantita"] - 1e-9:
            stato = "completata"
        st_op = "in_corso" if o["status"] in ("lanciato", "pianificato") else o["status"]
        await db.ordini_produzione.update_one({"id": o["id"], "company_id": o["company_id"]}, {"$set": {f"fasi.{idx}.tempi": regs, f"fasi.{idx}.stato": stato, "status": st_op,
                                                                                                     **{f"fasi.{idx}.{k}": v for k, v in tot.items()}, **(extra or {})}})

    @r.get("/fasi")
    async def fasi(centro_id: Optional[str] = None, t: dict = Depends(tenant)):
        out = []
        async for o in db.ordini_produzione.find({"company_id": t["cid"], "status": {"$in": ["lanciato", "in_corso"]}}, {"_id": 0, "versamenti": 0}):
            for i, f in enumerate(o["fasi"]):
                if (centro_id and f["centro_id"] != centro_id) or f.get("stato") == "completata":
                    continue
                prev = next((x for x in o["fasi"][:i] if x.get("stato") != "completata"), None)
                out.append({"op_id": o["id"], "numero_display": o["numero_display"], "codice": o["codice"], "descrizione": o["descrizione"], "quantita": o["quantita"],
                            "unita_misura": o.get("unita_misura") or "", "data_consegna": o.get("data_consegna") or "", "cliente": o.get("cliente"), "idx": i, "fase": f["descrizione"],
                            "centro_id": f["centro_id"], "centro": f.get("centro") or "", "esterno": bool(f.get("esterno")), "fornitore": f.get("fornitore") or "",
                            "stato": f.get("stato") or "da_fare", "buoni": f.get("buoni") or 0, "scarti": f.get("scarti") or 0, "avviata_at": f.get("avviata_at"),
                            "operatore": f.get("operatore") or "", "minuti_previsti": f.get("minuti_previsti") or 0, "minuti_effettivi": f.get("minuti_effettivi") or 0,
                            "terzi_inviati": f.get("terzi_inviati") or 0, "inizio_prev": f.get("inizio_prev"), "fine_prev": f.get("fine_prev"),
                            "fase_precedente_aperta": prev["descrizione"] if prev else None})
        return sorted(out, key=lambda x: (x["inizio_prev"] or "9999", x["numero_display"], x["idx"]))

    @r.post("/ordini/{oid}/fasi/{idx}/inizia")
    async def inizia(oid: str, idx: int, body: IniziaIn, t: dict = Depends(tenant)):
        async with locks.setdefault(t["cid"], asyncio.Lock()):
            o, f = await _fase(t["cid"], oid, idx)
            if f.get("esterno"):
                raise HTTPException(400, "Fase presso terzi: usa \"Invia a terzista\"")
            if f.get("stato") in ("completata", "in_lavorazione"):
                raise HTTPException(400, "Fase gi\u00e0 avviata o completata")
            await db.ordini_produzione.update_one({"id": oid, "company_id": t["cid"]}, {"$set": {f"fasi.{idx}.stato": "in_lavorazione", f"fasi.{idx}.avviata_at": _now(),
                                                                                              f"fasi.{idx}.operatore": body.operatore or t["user"].get("name") or "",
                                                                                              "status": "in_corso" if o["status"] == "lanciato" else o["status"]}})
        return {"ok": True}

    @r.post("/ordini/{oid}/fasi/{idx}/dichiara")
    async def dichiara(oid: str, idx: int, body: DichiaraIn, t: dict = Depends(tenant)):
        if body.data > date.today().isoformat():
            raise ferr(400, "data", "La data non pu\u00f2 essere futura")
        async with locks.setdefault(t["cid"], asyncio.Lock()):
            o, f = await _fase(t["cid"], oid, idx)
            if f.get("esterno"):
                raise HTTPException(400, "Fase presso terzi: registra il rientro dal documento di conto lavoro")
            minuti = body.minuti
            if minuti is None:
                if not f.get("avviata_at"):
                    raise ferr(422, "minuti", "Indica i minuti lavorati")
                minuti = round((datetime.now(timezone.utc) - datetime.fromisoformat(f["avviata_at"])).total_seconds() / 60, 1)
            if minuti <= 0 and body.buoni + body.scarti <= 0:
                raise ferr(422, "buoni", "Indica pezzi buoni, scarti o minuti")
            regs = (f.get("tempi") or []) + [{"id": str(uuid.uuid4()), "data": body.data, "minuti": minuti, "buoni": body.buoni, "scarti": body.scarti,
                                               "operatore": body.operatore or f.get("operatore") or "", "note": body.note or "", "at": _now(), "by": t["user"].get("name") or t["user"]["email"]}]
            await _aggiorna(o, idx, f, regs, "completata" if body.completa else "sospesa", {f"fasi.{idx}.avviata_at": None})
        return {"ok": True, "minuti": minuti}

    @r.post("/ordini/{oid}/fasi/{idx}/terzi")
    async def invia_terzi(oid: str, idx: int, body: TerziIn, t: dict = Depends(tenant)):
        cid = t["cid"]
        if body.data > date.today().isoformat():
            raise ferr(400, "data", "La data non pu\u00f2 essere futura")
        async with locks.setdefault(cid, asyncio.Lock()):
            o, f = await _fase(cid, oid, idx)
            c = await db.centri_lavoro.find_one({"id": f["centro_id"], "company_id": cid}, {"_id": 0})
            if (f.get("terzi_inviati") or 0) + body.quantita > o["quantita"] + 1e-9:
                raise ferr(422, "quantita", f"Già inviati {f.get('terzi_inviati') or 0:g} su {o['quantita']:g}: non puoi inviare più della quantità dell'ordine")
            if not c or not c.get("esterno") or not c.get("fornitore_id"):
                raise HTTPException(400, "La fase non \u00e8 su un centro esterno con fornitore: impostalo in Centri di lavoro")
            p = await db.parties.find_one({"id": c["fornitore_id"], "company_id": cid}, {"_id": 0, "listino": 0})
            if not p:
                raise HTTPException(400, "Fornitore del centro esterno non trovato")
            anno = int(body.data[:4])
            last = await db.conto_lavoro.find_one({"company_id": cid, "anno": anno}, {"_id": 0, "numero": 1}, sort=[("numero", -1)])
            n = ((last or {}).get("numero") or 0) + 1
            d = {"id": str(uuid.uuid4()), "company_id": cid, "anno": anno, "numero": n, "numero_display": f"CL {n}/{anno}", "data": body.data, "op_id": oid,
                 "op_numero": o["numero_display"], "fase_idx": idx, "fase": f["descrizione"], "article_id": o["article_id"], "codice": o["codice"], "descrizione": o["descrizione"],
                 "unita_misura": o.get("unita_misura") or "", "quantita": body.quantita, "rientrata": 0, "rientri": [], "status": "aperto", "note": body.note or "",
                 "fornitore_id": p["id"], "fornitore": {k: p.get(k) or "" for k in ("denominazione", "partita_iva", "indirizzo", "cap", "comune", "provincia")},
                 "costo_pezzo": c.get("costo_pezzo") or 0, "created_at": _now(), "created_by": t["user"].get("name") or t["user"]["email"]}
            await db.conto_lavoro.insert_one(dict(d))
            await db.ordini_produzione.update_one({"id": oid, "company_id": cid}, {"$set": {f"fasi.{idx}.stato": "presso_terzi", f"fasi.{idx}.terzi_inviati": round((f.get("terzi_inviati") or 0) + body.quantita, 4),
                                                                                         "status": "in_corso" if o["status"] == "lanciato" else o["status"]}})
        d.pop("_id", None)
        return d

    @r.get("/conto-lavoro")
    async def conto_lavoro(t: dict = Depends(tenant)):
        return await db.conto_lavoro.find({"company_id": t["cid"]}, {"_id": 0}).sort([("data", -1), ("numero", -1)]).to_list(2000)

    async def _cl(cid, clid):
        d = await db.conto_lavoro.find_one({"id": clid, "company_id": cid}, {"_id": 0})
        if not d:
            raise HTTPException(404, "Documento di conto lavoro non trovato")
        return d

    @r.post("/conto-lavoro/{clid}/rientro")
    async def rientro(clid: str, body: RientroIn, t: dict = Depends(tenant)):
        cid = t["cid"]
        if body.data > date.today().isoformat():
            raise ferr(400, "data", "La data non pu\u00f2 essere futura")
        q = round(body.buoni + body.scarti, 4)
        async with locks.setdefault(cid, asyncio.Lock()):
            d = await _cl(cid, clid)
            if q <= 0:
                raise ferr(422, "buoni", "Indica i pezzi rientrati")
            if q > d["quantita"] - d["rientrata"] + 1e-9:
                raise ferr(422, "buoni", f"Rientro superiore al residuo presso il terzista ({round(d['quantita'] - d['rientrata'], 4):g})")
            o, f = await _fase(cid, d["op_id"], d["fase_idx"], aperto=False)
            costo = round(q * body.costo_unitario, 2)
            rid = str(uuid.uuid4())
            regs = (f.get("tempi") or []) + [{"id": rid, "data": body.data, "minuti": 0, "buoni": body.buoni, "scarti": body.scarti, "costo": costo, "cl_id": clid,
                                               "operatore": d["fornitore"]["denominazione"], "note": f"Rientro {d['numero_display']}", "at": _now(), "by": t["user"].get("name") or t["user"]["email"]}]
            rientrata = round(d["rientrata"] + q, 4)
            aperti = await db.conto_lavoro.count_documents({"company_id": cid, "op_id": d["op_id"], "fase_idx": d["fase_idx"], "status": "aperto", "id": {"$ne": clid}})
            chiuso = rientrata >= d["quantita"] - 1e-9
            await _aggiorna(o, d["fase_idx"], f, regs, "presso_terzi" if (aperti or not chiuso) else "completata")
            await db.conto_lavoro.update_one({"id": clid}, {"$set": {"rientrata": rientrata, "status": "rientrato" if chiuso else "aperto"},
                                                             "$push": {"rientri": {"id": rid, **body.model_dump(), "costo": costo, "at": _now()}}})
        return await _cl(cid, clid)

    @r.get("/conto-lavoro/{clid}/pdf")
    async def cl_pdf(clid: str, t: dict = Depends(tenant)):
        d = await _cl(t["cid"], clid)
        return Response(_pdf(t["company"], d), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="Conto_lavoro_{d["numero"]}_{d["anno"]}.pdf"'})

    return r

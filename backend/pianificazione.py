import asyncio
import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ordini_core import OP_APERTI, STATI_APERTI

MODO = Literal["avanti", "indietro"]
MAX_GIORNI = 730
GIORNI_STD = [0, 1, 2, 3, 4]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def capacita(c: dict, d: date) -> float:
    if c.get("esterno"):
        return 0.0
    if d.weekday() not in (c.get("giorni") if c.get("giorni") is not None else GIORNI_STD) or d.isoformat() in (c.get("chiusure") or []):
        return 0.0
    return float(c.get("ore_giorno") or 8) * 60 * int(c.get("macchine") or 1)


def residuo_fase(o: dict, f: dict) -> float:
    if f.get("stato") == "completata":
        return 0.0
    q = max(o["quantita"] - max(o.get("prodotta") or 0, f.get("buoni") or 0), 0)
    if q <= 1e-9:
        return 0.0
    setup = 0 if (f.get("buoni") or f.get("minuti_effettivi")) else f["setup_min"]
    return round(setup + f["minuti_pezzo"] * q, 2)


def _alloca(c: dict, load: dict, start: date, minuti: float, avanti=True, limite: Optional[date] = None):
    piano, rem, d = [], minuti, start
    for _ in range(MAX_GIORNI):
        if not avanti and limite and d < limite:
            return None
        free = capacita(c, d) - load.get(d.isoformat(), 0)
        if free > 0.01:
            use = min(free, rem)
            piano.append([d.isoformat(), round(use, 2)])
            rem -= use
            if rem <= 0.01:
                return sorted(piano)
        d += timedelta(days=1 if avanti else -1)
    return None


def _applica(load: dict, centro_id: str, piano: list):
    m = load.setdefault(centro_id, {})
    for g, mm in piano:
        m[g] = round(m.get(g, 0) + mm, 2)


def pianifica_op(o: dict, centri: dict, load: dict, modo: str, oggi: date, inizio: Optional[date] = None) -> dict:
    fasi = o["fasi"]

    def avanti(t: date, ld: dict):
        out = []
        for f in fasi:
            c = centri.get(f["centro_id"]) or {}
            if f.get("stato") == "completata":
                out.append(None)
                continue
            if c.get("esterno") or f.get("esterno"):
                gg = max(int(c.get("giorni_terzi") or 1), 1)
                out.append({"inizio": t.isoformat(), "fine": (t + timedelta(days=gg)).isoformat(), "piano": [], "esterno": True})
                t += timedelta(days=gg)
                continue
            m = residuo_fase(o, f)
            if m <= 0:
                out.append(None)
                continue
            p = _alloca(c, ld.get(f["centro_id"], {}), t, m)
            if p is None:
                out.append({"inizio": t.isoformat(), "fine": t.isoformat(), "piano": [], "senza_capacita": True})
                continue
            _applica(ld, f["centro_id"], p)
            out.append({"inizio": p[0][0], "fine": p[-1][0], "piano": p})
            t = _d(p[-1][0])
        return out

    def indietro(t: date, ld: dict):
        out = [None] * len(fasi)
        for i in reversed(range(len(fasi))):
            f = fasi[i]
            c = centri.get(f["centro_id"]) or {}
            if f.get("stato") == "completata":
                continue
            if c.get("esterno") or f.get("esterno"):
                gg = max(int(c.get("giorni_terzi") or 1), 1)
                ini = t - timedelta(days=gg)
                if ini < oggi:
                    return None
                out[i] = {"inizio": ini.isoformat(), "fine": t.isoformat(), "piano": [], "esterno": True}
                t = ini
                continue
            m = residuo_fase(o, f)
            if m <= 0:
                continue
            p = _alloca(c, ld.get(f["centro_id"], {}), t, m, avanti=False, limite=oggi)
            if p is None:
                return None
            _applica(ld, f["centro_id"], p)
            out[i] = {"inizio": p[0][0], "fine": p[-1][0], "piano": p}
            t = _d(p[0][0])
        return out

    res, usato = None, "avanti"
    if modo == "indietro" and o.get("data_consegna") and inizio is None:
        tmp = {k: dict(v) for k, v in load.items()}
        res = indietro(_d(o["data_consegna"]), tmp)
        if res is not None:
            load.clear()
            load.update(tmp)
            usato = "indietro"
    if res is None:
        res = avanti(max(inizio or oggi, oggi), load)
    piene = [x for x in res if x]
    ini = min((x["inizio"] for x in piene), default=None)
    fine = max((x["fine"] for x in piene), default=None)
    return {"fasi": res, "data_inizio": ini, "data_fine": fine, "modo_usato": usato,
            "in_ritardo": bool(o.get("data_consegna") and fine and fine > o["data_consegna"]),
            "senza_capacita": any(x.get("senza_capacita") for x in piene)}


def giorni_lav(d: date, n: int, avanti=True) -> date:
    step = 1 if avanti else -1
    while n > 0:
        d += timedelta(days=step)
        if d.weekday() < 5:
            n -= 1
    return d


def lead_produzione(bom: dict, art: dict, centri: dict, q: float) -> int:
    gg = 0
    for f in bom.get("fasi") or []:
        c = centri.get(f["centro_id"]) or {}
        if c.get("esterno"):
            gg += max(int(c.get("giorni_terzi") or 1), 1)
            continue
        cap = float(c.get("ore_giorno") or 8) * 60 * int(c.get("macchine") or 1)
        gg += math.ceil((f["setup_min"] + f["minuti_pezzo"] * q) / cap) if cap else 1
    return max(gg + int(art.get("lead_time_giorni") or 0), 1)


class CalcolaIn(BaseModel):
    modo: MODO = "avanti"


class SpostaIn(BaseModel):
    data_inizio: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


def build(db, tenant, deps) -> APIRouter:
    r = APIRouter(prefix="/api/produzione")
    locks = {}

    async def _centri(cid):
        return {c["id"]: c async for c in db.centri_lavoro.find({"company_id": cid}, {"_id": 0})}

    def _carico_da(o: dict, load: dict):
        for f in o["fasi"]:
            if f.get("piano") and f.get("stato") != "completata":
                _applica(load, f["centro_id"], f["piano"])

    async def _salva(o: dict, res: dict, bloccato: bool):
        upd = {"data_inizio": res["data_inizio"], "data_fine": res["data_fine"], "in_ritardo": res["in_ritardo"], "modo_usato": res["modo_usato"],
               "senza_capacita": res["senza_capacita"], "bloccato": bloccato, "schedulato_at": _now()}
        for i, x in enumerate(res["fasi"]):
            upd[f"fasi.{i}.inizio_prev"] = (x or {}).get("inizio")
            upd[f"fasi.{i}.fine_prev"] = (x or {}).get("fine")
            upd[f"fasi.{i}.piano"] = (x or {}).get("piano") or []
        await db.ordini_produzione.update_one({"id": o["id"], "company_id": o["company_id"]}, {"$set": upd})

    async def schedula(cid: str, modo: str) -> dict:
        oggi = date.today()
        centri = await _centri(cid)
        ops = await db.ordini_produzione.find({"company_id": cid, "status": {"$in": OP_APERTI}}, {"_id": 0}).to_list(5000)
        load, n, rit = {}, 0, 0
        for o in ops:
            if o.get("bloccato") and o.get("data_inizio"):
                _carico_da(o, load)
        ops.sort(key=lambda o: (o["status"] == "pianificato", o.get("data_consegna") or "9999-12-31", o["anno"], o["numero"]))
        for o in ops:
            if o.get("bloccato") and o.get("data_inizio"):
                rit += bool(o.get("in_ritardo"))
                continue
            res = pianifica_op(o, centri, load, modo, oggi)
            await _salva(o, res, False)
            n += 1
            rit += res["in_ritardo"]
        await db.companies.update_one({"id": cid}, {"$set": {"pianificazione_modo": modo, "pianificazione_at": _now()}})
        return {"ordini": n, "in_ritardo": rit, "modo": modo}

    @r.post("/pianificazione/calcola")
    async def calcola(body: CalcolaIn, t: dict = Depends(tenant)):
        async with locks.setdefault(t["cid"], asyncio.Lock()):
            return await schedula(t["cid"], body.modo)

    @r.post("/pianificazione/ordini/{oid}/sposta")
    async def sposta(oid: str, body: SpostaIn, t: dict = Depends(tenant)):
        cid = t["cid"]
        async with locks.setdefault(cid, asyncio.Lock()):
            o = await db.ordini_produzione.find_one({"id": oid, "company_id": cid, "status": {"$in": OP_APERTI}}, {"_id": 0})
            if not o:
                raise HTTPException(404, "Ordine di produzione non trovato o gi\u00e0 completato")
            load = {}
            async for x in db.ordini_produzione.find({"company_id": cid, "status": {"$in": OP_APERTI}, "id": {"$ne": oid}}, {"_id": 0, "fasi": 1}):
                _carico_da(x, load)
            res = pianifica_op(o, await _centri(cid), load, "avanti", date.today(), _d(body.data_inizio))
            await _salva(o, res, True)
            return res

    @r.post("/pianificazione/ordini/{oid}/sblocca")
    async def sblocca(oid: str, t: dict = Depends(tenant)):
        res = await db.ordini_produzione.update_one({"id": oid, "company_id": t["cid"]}, {"$set": {"bloccato": False}})
        if not res.matched_count:
            raise HTTPException(404, "Ordine di produzione non trovato")
        return {"ok": True}

    @r.get("/pianificazione")
    async def vista(da: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"), giorni: int = 28, t: dict = Depends(tenant)):
        cid = t["cid"]
        start = _d(da) if da else date.today()
        giorni = min(max(giorni, 7), 120)
        days = [(start + timedelta(days=i)).isoformat() for i in range(giorni)]
        centri = await _centri(cid)
        ops = await db.ordini_produzione.find({"company_id": cid, "status": {"$in": OP_APERTI}}, {"_id": 0, "versamenti": 0}).sort([("data_inizio", 1), ("numero", 1)]).to_list(5000)
        load = {}
        for o in ops:
            _carico_da(o, load)
        out_c = []
        for c in sorted(centri.values(), key=lambda x: x["codice"]):
            celle = {g: {"capacita": capacita(c, _d(g)), "carico": round(load.get(c["id"], {}).get(g, 0), 2)} for g in days}
            if c.get("esterno"):
                for o in ops:
                    for f in o["fasi"]:
                        if f["centro_id"] == c["id"] and f.get("inizio_prev") and f.get("stato") != "completata":
                            for g in days:
                                if f["inizio_prev"] <= g <= f["fine_prev"]:
                                    celle[g]["terzi"] = celle[g].get("terzi", 0) + 1
            out_c.append({"id": c["id"], "codice": c["codice"], "descrizione": c["descrizione"], "esterno": bool(c.get("esterno")), "fornitore": c.get("fornitore") or "", "giorni": celle})
        ordini = [{"id": o["id"], "numero_display": o["numero_display"], "codice": o["codice"], "descrizione": o["descrizione"], "quantita": o["quantita"], "prodotta": o["prodotta"],
                   "status": o["status"], "data_consegna": o.get("data_consegna") or "", "data_inizio": o.get("data_inizio"), "data_fine": o.get("data_fine"),
                   "in_ritardo": bool(o.get("in_ritardo")), "bloccato": bool(o.get("bloccato")), "senza_capacita": bool(o.get("senza_capacita")), "cliente": o.get("cliente"),
                   "fasi": [{"idx": i, "descrizione": f["descrizione"], "centro_id": f["centro_id"], "centro": f.get("centro") or "", "inizio": f.get("inizio_prev"), "fine": f.get("fine_prev"),
                             "minuti": round(sum(x[1] for x in f.get("piano") or []), 2), "stato": f.get("stato") or "da_fare", "esterno": bool(f.get("esterno"))} for i, f in enumerate(o["fasi"])]}
                  for o in ops]
        comp = await db.companies.find_one({"id": cid}, {"_id": 0, "pianificazione_modo": 1, "pianificazione_at": 1}) or {}
        return {"giorni": days, "centri": out_c, "ordini": ordini, "modo": comp.get("pianificazione_modo") or "avanti", "calcolata_at": comp.get("pianificazione_at"),
                "da_pianificare": sum(1 for o in ops if not o.get("data_inizio"))}

    # ---- MRP a fasi temporali
    @r.get("/mrp")
    async def mrp(modo: MODO = "avanti", t: dict = Depends(tenant)):
        cid = t["cid"]
        oggi = date.today()
        arts = {a["id"]: a async for a in db.articles.find({"company_id": cid, "gestione_magazzino": True}, {"_id": 0})}
        bom = {d["article_id"]: d async for d in db.distinte.find({"company_id": cid}, {"_id": 0})}
        centri = await _centri(cid)
        llc = {}

        def level(aid, depth=0, seen=()):
            if aid in seen:
                return
            llc[aid] = max(llc.get(aid, 0), depth)
            for c in (bom.get(aid) or {}).get("componenti", []):
                level(c["article_id"], depth + 1, seen + (aid,))
        for aid in list(arts) + list(bom):
            level(aid)
        ev = {aid: [] for aid in arts}

        def add(aid, data, q, tipo, rif):
            if aid in ev and abs(q) > 1e-9:
                ev[aid].append({"data": data, "quantita": round(q, 4), "tipo": tipo, "rif": rif})
        async for o in db.orders.find({"company_id": cid, "status": {"$in": STATI_APERTI}}, {"_id": 0, "tipo": 1, "lines": 1, "data": 1, "data_consegna": 1, "numero_display": 1, "party": 1}):
            dt = o.get("data_consegna") or o["data"]
            for ln in o["lines"]:
                res = (ln["quantita"] - (ln.get("evasa") or 0))
                if ln.get("article_id") and res > 1e-9:
                    if o["tipo"] == "cliente":
                        add(ln["article_id"], dt, -res, "ordine_cliente", f"{o['numero_display']} {(o.get('party') or {}).get('denominazione') or ''}".strip())
                    else:
                        add(ln["article_id"], dt, res, "ordine_fornitore", o["numero_display"])
        async for op in db.ordini_produzione.find({"company_id": cid, "status": {"$in": OP_APERTI}}, {"_id": 0, "versamenti": 0}):
            res = max(op["quantita"] - (op.get("prodotta") or 0), 0)
            if res <= 0:
                continue
            add(op["article_id"], op.get("data_fine") or op.get("data_consegna") or op["data"], res, "ordine_produzione", op["numero_display"])
            for c in op["componenti"]:
                add(c["article_id"], op.get("data_inizio") or op["data"], -c["quantita"] * res, "impegno_produzione", op["numero_display"])
        prod, acq, det = [], [], {}
        for aid in sorted(arts, key=lambda x: llc.get(x, 0)):
            a = arts[aid]
            safety = float(a.get("scorta_minima") or 0)
            saldo = float(a.get("giacenza") or 0)
            righe = [{"data": oggi.isoformat(), "tipo": "giacenza", "rif": "Giacenza attuale", "quantita": round(saldo, 4), "saldo": round(saldo, 4)}]
            gruppi_d = {oggi.isoformat(): []}
            for x in ev[aid]:
                gruppi_d.setdefault(max(x["data"], oggi.isoformat()), []).append(x)
            for g in sorted(gruppi_d):
                rif = ""
                for x in sorted(gruppi_d[g], key=lambda x: x["quantita"] < 0):
                    saldo += x["quantita"]
                    righe.append({**x, "saldo": round(saldo, 4)})
                    rif = rif or (x["rif"] if x["quantita"] < 0 else "")
                e = {"data": g, "rif": rif}
                if saldo >= safety - 1e-9:
                    continue
                need = safety - saldo
                due = max(_d(e["data"]), oggi)
                lm = float(a.get("lotto_minimo") or 0)
                q = max(need, lm)
                if aid in bom:
                    q = round(max(q, float(bom[aid].get("lotto") or 0)), 4)
                    lt = lead_produzione(bom[aid], a, centri, q)
                    if modo == "indietro":
                        ini = giorni_lav(due, lt, False)
                        rit = ini < oggi
                        ini = max(ini, oggi)
                        fine = giorni_lav(ini, lt) if rit else due
                    else:
                        ini, fine = oggi, giorni_lav(oggi, lt)
                        rit = fine > due
                    prod.append({"article_id": aid, "codice": a["codice"], "descrizione": a["descrizione"], "unita_misura": a.get("unita_misura") or "", "quantita": q,
                                 "data_fabbisogno": due.isoformat(), "data_inizio": ini.isoformat(), "data_fine": fine.isoformat(), "lead_time": lt, "in_ritardo": rit,
                                 "livello": llc.get(aid, 0), "rif": e["rif"] or "Scorta minima"})
                    for c in bom[aid]["componenti"]:
                        add(c["article_id"], ini.isoformat(), -c["quantita"] * q, "fabbisogno_dipendente", f"Proposta {a['codice']}")
                    tipo = "proposta_produzione"
                else:
                    mult = float(a.get("scorta_riordino") or 0)
                    if mult > 0:
                        q = math.ceil(round(q / mult, 6)) * mult
                    q = round(q, 4)
                    lt = int(a.get("lead_time_giorni") or 0)
                    if modo == "indietro":
                        ordn = giorni_lav(due, lt, False)
                        rit = ordn < oggi
                        ordn = max(ordn, oggi)
                        arr = giorni_lav(ordn, lt) if rit else due
                    else:
                        ordn, arr = oggi, giorni_lav(oggi, lt)
                        rit = arr > due
                    acq.append({"article_id": aid, "codice": a["codice"], "descrizione": a["descrizione"], "quantita": q, "unita_misura": a.get("unita_misura") or "",
                                "aliquota": a.get("aliquota", 22), "natura": a.get("natura") or "", "prezzo_unitario": round(float(a.get("costo_medio") or 0), 4), "sconto": "",
                                "fornitore_abituale": a.get("fornitore_abituale") or "", "data_fabbisogno": due.isoformat(), "data_ordine": ordn.isoformat(),
                                "data_consegna": arr.isoformat(), "lead_time": lt, "in_ritardo": rit, "rif": e["rif"] or "Scorta minima"})
                    tipo = "proposta_acquisto"
                saldo += q
                righe.append({"data": due.isoformat(), "tipo": tipo, "rif": "Proposta MRP", "quantita": q, "saldo": round(saldo, 4)})
            if len(righe) > 1:
                det[aid] = {"codice": a["codice"], "descrizione": a["descrizione"], "scorta_minima": safety, "livello": llc.get(aid, 0), "righe": righe}
        forn = {_norm(p["denominazione"]): p async for p in db.parties.find({"company_id": cid, "tipo": "fornitore"}, {"_id": 0, "id": 1, "denominazione": 1})}
        gruppi = {}
        for x in acq:
            p = forn.get(_norm(x["fornitore_abituale"]))
            k = p["id"] if p else f"nome:{_norm(x['fornitore_abituale'])}"
            g = gruppi.setdefault(k, {"chiave": k, "party_id": p["id"] if p else "", "fornitore": p["denominazione"] if p else x["fornitore_abituale"], "lines": []})
            g["lines"].append(x)
        for g in gruppi.values():
            g["data_ordine"] = min(x["data_ordine"] for x in g["lines"])
            g["data_consegna"] = min(x["data_consegna"] for x in g["lines"])
            g["in_ritardo"] = any(x["in_ritardo"] for x in g["lines"])
        return {"modo": modo, "produrre": prod, "acquistare": sorted(gruppi.values(), key=lambda g: (not g["party_id"], g["data_ordine"])), "dettaglio": det}

    return r

# Iteration 134: MRP a fasi temporali, pianificazione a capacità finita (avanti/indietro, sposta/sblocca), centri con calendario,
# avanzamento reparto (inizia/dichiara), lavorazioni presso terzi (conto lavoro, rientro, PDF), costi terzi nel consuntivo.
# Run: pytest tests/test_iteration134_mrp_pianificazione.py -v -n 0   (T134_KEEP=1 keeps data for UI). Dates computed for today = 2026-11-28 (Sat) but derived dynamically where possible.
import io
import json
import os
import random
import sys
from datetime import date, timedelta

import pytest
import requests
from pypdf import PdfReader

sys.path.insert(0, os.path.dirname(__file__))
from test_iteration7_pa_scartate_registro import API, mongo  # noqa: E402

RUN = os.environ.get("T134_RUN") or str(random.randint(100000, 999999))
TOK, UID = "test_session_t134_admin", "test-user-t134-admin"
TODAY = date.today()
ST = {}
P = f"{API}/produzione"


def wd(d, n, fwd=True):
    s = 1 if fwd else -1
    while n > 0:
        d += timedelta(days=s)
        if d.weekday() < 5:
            n -= 1
    return d


def next_monday(d):
    return d + timedelta(days=(7 - d.weekday()) % 7 or 7) if d.weekday() >= 5 else d


def sess(cid=None):
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {TOK}"
    s.headers["X-Requested-With"] = "invoix"
    c = cid or ST.get("cid")
    if c:
        s.headers["X-Company-Id"] = c
    return s


def clean():
    mongo('db.companies.find({denominazione:/^TEST_T134/}).forEach(c=>{db.getCollectionNames().forEach(k=>{if(k!=="companies") db[k].deleteMany({company_id:c.id})});'
          'db.users.updateMany({}, {$pull:{company_ids:c.id}}); db.companies.deleteOne({id:c.id});});'
          f'db.users.deleteMany({{user_id:"{UID}"}}); db.user_sessions.deleteMany({{user_id:"{UID}"}});')


def party(tipo, name, piva):
    r = sess().post(f"{API}/parties", json={"tipo": tipo, "denominazione": name, "partita_iva": piva, "codice_fiscale": piva, "codice_destinatario": "ABC1234",
                                            "indirizzo": "Via X 1", "cap": "20100", "comune": "Milano", "provincia": "MI", "nazione": "IT"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def art(codice, **kw):
    r = sess().post(f"{API}/articles", json={"codice": codice, "descrizione": f"TEST_T134 {codice}", "unita_misura": "PZ", "prezzo": 10, "aliquota": 22,
                                              "gestione_magazzino": True, **kw})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def op(oid):
    return next(o for o in sess().get(f"{P}/ordini").json() if o["id"] == oid)


@pytest.fixture(scope="module", autouse=True)
def setup():
    clean()
    mongo(f'db.users.insertOne({{user_id:"{UID}", email:"test.user.t134.admin@example.com", name:"TEST_T134 admin", picture:"", role:"admin", status:"approved", company_ids:[], created_at:new Date().toISOString()}});'
          f'db.user_sessions.insertOne({{user_id:"{UID}", session_token:"{TOK}", expires_at:new Date(Date.now()+864e5), created_at:new Date().toISOString()}});')
    piva = "13" + RUN + "134"
    r = sess("x").post(f"{API}/companies", json={"denominazione": f"TEST_T134 Pianif {RUN} Srl", "partita_iva": piva, "codice_fiscale": piva, "regime_fiscale": "RF01",
                                                 "indirizzo": "Via Roma 1", "cap": "00100", "comune": "Roma", "provincia": "RM", "nazione": "IT"})
    assert r.status_code == 200, r.text
    ST["cid"] = r.json()["id"]
    ST["TERZ"] = party("fornitore", "TEST_T134 Terzista", "01234567897")
    ST["FORN"] = party("fornitore", "TEST_T134 Fornitore", "09876543217")
    ST["CLI"] = party("cliente", "TEST_T134 Cliente", "12345678903")
    yield
    if os.environ.get("T134_KEEP"):
        print("\nKEEP", RUN, json.dumps({k: v for k, v in ST.items() if isinstance(v, str)}))
    else:
        clean()


class TestMrpPianificazione:
    # Centri: internal with calendar/closures, external with terzista; external w/o fornitore -> 422
    def test_01_centri(self):
        s = sess()
        ST["clos"] = next_monday(TODAY) + timedelta(days=1)  # Tuesday closure
        c1 = s.post(f"{P}/centri", json={"codice": "C1", "descrizione": "TEST Taglio", "costo_orario": 60, "ore_giorno": 8, "macchine": 1,
                                          "giorni": [0, 1, 2, 3, 4, 9], "chiusure": [ST["clos"].isoformat(), "bad"]})
        assert c1.status_code == 200, c1.text
        assert c1.json()["giorni"] == [0, 1, 2, 3, 4] and c1.json()["chiusure"] == [ST["clos"].isoformat()]
        c2 = s.post(f"{P}/centri", json={"codice": "C2", "descrizione": "TEST Montaggio", "costo_orario": 30, "ore_giorno": 4, "macchine": 2, "giorni": [0, 1, 2, 3, 4, 5]})
        assert c2.status_code == 200, c2.text
        bad = s.post(f"{P}/centri", json={"codice": "E0", "descrizione": "TEST ext", "esterno": True, "giorni_terzi": 3})
        assert bad.status_code == 422, bad.text
        e1 = s.post(f"{P}/centri", json={"codice": "E1", "descrizione": "TEST Zincatura", "esterno": True, "fornitore_id": ST["TERZ"], "giorni_terzi": 3, "costo_pezzo": 2})
        assert e1.status_code == 200, e1.text
        assert e1.json()["fornitore"] == "TEST_T134 Terzista" and e1.json()["esterno"] is True
        ST["C1"], ST["C2"], ST["E1"] = c1.json()["id"], c2.json()["id"], e1.json()["id"]
        rows = {c["id"]: c for c in s.get(f"{P}/centri").json()}
        assert rows[ST["C2"]]["macchine"] == 2 and rows[ST["C2"]]["ore_giorno"] == 4 and rows[ST["E1"]]["costo_pezzo"] == 2

    # Articles lotto_minimo / lead_time_giorni persisted; BOM with external phase
    def test_02_articoli_distinta(self):
        s = sess()
        ST["RM"] = art("TEST_RM", scorta_riordino=50, lead_time_giorni=5, fornitore_abituale="TEST_T134 Fornitore")
        ST["PF"] = art("TEST_PF", lotto_minimo=20)
        a = {x["id"]: x for x in s.get(f"{API}/articles").json()} if isinstance(s.get(f"{API}/articles").json(), list) else None
        if a is None:
            a = {x["id"]: x for x in s.get(f"{API}/articles").json().get("items", [])}
        assert a[ST["RM"]]["lead_time_giorni"] == 5 and a[ST["PF"]]["lotto_minimo"] == 20, a.get(ST["PF"])
        d = s.post(f"{P}/distinte", json={"article_id": ST["PF"], "lotto": 1, "componenti": [{"article_id": ST["RM"], "quantita": 2}],
                                          "fasi": [{"descrizione": "Taglio", "centro_id": ST["C1"], "setup_min": 60, "minuti_pezzo": 30},
                                                   {"descrizione": "Zincatura", "centro_id": ST["E1"], "setup_min": 0, "minuti_pezzo": 0},
                                                   {"descrizione": "Montaggio", "centro_id": ST["C2"], "setup_min": 0, "minuti_pezzo": 6}]})
        assert d.status_code == 200, d.text
        assert d.json()["costo"] if "costo" in d.json() else True
        ST["cons"] = wd(TODAY, 15)
        o = s.post(f"{API}/ordini/cliente", json={"data": TODAY.isoformat(), "party_id": ST["CLI"], "data_consegna": ST["cons"].isoformat(), "lines": [
            {"descrizione": "PF", "article_id": ST["PF"], "quantita": 10, "prezzo_unitario": 50, "aliquota": 22, "unita_misura": "PZ"}]})
        assert o.status_code == 200, o.text

    # MRP avanti: lotto minimo 20, lead 6 gg (2+3+1), component 40 -> rounded to 50, grouped per fornitore
    def test_03_mrp_avanti(self):
        m = sess().get(f"{P}/mrp", params={"modo": "avanti"}).json()
        prod = {x["article_id"]: x for x in m["produrre"]}
        p = prod[ST["PF"]]
        assert p["quantita"] == 20 and p["lead_time"] == 6, p
        assert p["data_fabbisogno"] == ST["cons"].isoformat() and p["data_inizio"] == TODAY.isoformat() and p["data_fine"] == wd(TODAY, 6).isoformat() and not p["in_ritardo"], p
        g = [x for x in m["acquistare"] if x["party_id"] == ST["FORN"]]
        assert len(g) == 1 and g[0]["fornitore"] == "TEST_T134 Fornitore", m["acquistare"]
        ln = g[0]["lines"][0]
        assert ln["article_id"] == ST["RM"] and ln["quantita"] == 50 and ln["data_ordine"] == TODAY.isoformat() and ln["data_consegna"] == wd(TODAY, 5).isoformat(), ln
        det = m["dettaglio"][ST["PF"]]["righe"]
        assert [r["tipo"] for r in det] == ["giacenza", "ordine_cliente", "proposta_produzione"] and [r["saldo"] for r in det] == [0, -10, 10], det

    # MRP indietro: production start = consegna - 6 working days; purchase order = start - 5 working days
    def test_04_mrp_indietro(self):
        m = sess().get(f"{P}/mrp", params={"modo": "indietro"}).json()
        p = {x["article_id"]: x for x in m["produrre"]}[ST["PF"]]
        ini = wd(ST["cons"], 6, False)
        assert p["data_inizio"] == ini.isoformat() and p["data_fine"] == ST["cons"].isoformat() and not p["in_ritardo"], p
        ln = [x for x in m["acquistare"] if x["party_id"] == ST["FORN"]][0]["lines"][0]
        assert ln["data_consegna"] == ini.isoformat() and ln["data_ordine"] == wd(ini, 5, False).isoformat() and not ln["in_ritardo"], ln
        assert sess().get(f"{P}/mrp", params={"modo": "x"}).status_code == 422

    # Genera OP from MRP and schedule forward on centre calendars (weekend + closure skipped, Saturday centre C2)
    def test_05_genera_calcola_avanti(self):
        s = sess()
        r = s.post(f"{P}/ordini/genera", json={"righe": [{"article_id": ST["PF"], "quantita": 20, "data": TODAY.isoformat(), "data_consegna": ST["cons"].isoformat()}]})
        assert r.status_code == 200, r.text
        ST["OP1"] = r.json()[0]["id"]
        c = s.post(f"{P}/pianificazione/calcola", json={"modo": "avanti"})
        assert c.status_code == 200 and c.json()["ordini"] == 1, c.text
        o = op(ST["OP1"])
        mon = next_monday(TODAY)
        f = o["fasi"]
        # Taglio 660 min @480/day: mon 480, tue closed, wed 180
        assert f[0]["piano"] == [[mon.isoformat(), 480], [(mon + timedelta(days=2)).isoformat(), 180]], f[0]
        assert f[1]["inizio_prev"] == (mon + timedelta(days=2)).isoformat() and f[1]["fine_prev"] == (mon + timedelta(days=5)).isoformat(), f[1]
        assert f[2]["piano"] == [[(mon + timedelta(days=5)).isoformat(), 120]], f[2]  # Saturday works on C2
        assert o["data_inizio"] == mon.isoformat() and o["data_fine"] == (mon + timedelta(days=5)).isoformat() and o["in_ritardo"] is False
        assert o["modo_usato"] == "avanti"

    # Indietro: backward from consegna; second OP with near consegna falls back to forward and flagged in_ritardo
    def test_06_calcola_indietro(self):
        s = sess()
        r = s.post(f"{P}/ordini", json={"article_id": ST["PF"], "quantita": 20, "data": TODAY.isoformat(), "data_consegna": wd(TODAY, 1).isoformat()})
        ST["OP2"] = r.json()["id"]
        c = s.post(f"{P}/pianificazione/calcola", json={"modo": "indietro"})
        assert c.status_code == 200 and c.json()["ordini"] == 2 and c.json()["in_ritardo"] == 1, c.text
        o1, o2 = op(ST["OP1"]), op(ST["OP2"])
        cons = ST["cons"]
        assert o1["modo_usato"] == "indietro" and o1["data_fine"] == cons.isoformat(), o1["data_fine"]
        assert o1["fasi"][2]["piano"][-1][0] <= cons.isoformat()
        assert o1["fasi"][1]["fine_prev"] <= o1["fasi"][2]["inizio_prev"] and o1["fasi"][0]["fine_prev"] <= o1["fasi"][1]["inizio_prev"]
        assert o1["data_inizio"] >= TODAY.isoformat() and o1["in_ritardo"] is False
        assert o2["modo_usato"] == "avanti" and o2["in_ritardo"] is True and o2["data_inizio"] == next_monday(TODAY).isoformat(), (o2["modo_usato"], o2["data_inizio"])
        v = s.get(f"{P}/pianificazione", params={"da": next_monday(TODAY).isoformat(), "giorni": 14}).json()
        c1 = next(x for x in v["centri"] if x["id"] == ST["C1"])
        assert c1["giorni"][ST["clos"].isoformat()]["capacita"] == 0 and c1["giorni"][next_monday(TODAY).isoformat()] == {"capacita": 480, "carico": 480}
        c2 = next(x for x in v["centri"] if x["id"] == ST["C2"])
        assert c2["giorni"][(next_monday(TODAY) + timedelta(days=5)).isoformat()]["capacita"] == 480
        e1 = next(x for x in v["centri"] if x["id"] == ST["E1"])
        assert e1["esterno"] and any(g.get("terzi") for g in e1["giorni"].values())
        assert v["modo"] == "indietro" and len(v["giorni"]) == 14 and {o["id"] for o in v["ordini"]} == {ST["OP1"], ST["OP2"]}

    # Sposta locks OP and respects others' load; calcola keeps locked OP; sblocca
    def test_07_sposta_sblocca(self):
        s = sess()
        mon2 = next_monday(TODAY) + timedelta(days=7)
        r = s.post(f"{P}/pianificazione/ordini/{ST['OP1']}/sposta", json={"data_inizio": mon2.isoformat()})
        assert r.status_code == 200, r.text
        assert r.json()["data_inizio"] == mon2.isoformat(), r.json()
        assert s.post(f"{P}/pianificazione/ordini/{ST['OP1']}/sposta", json={"data_inizio": "07/12/2026"}).status_code == 422
        assert s.post(f"{P}/pianificazione/ordini/nope/sposta", json={"data_inizio": mon2.isoformat()}).status_code == 404
        o = op(ST["OP1"])
        assert o["bloccato"] is True
        s.post(f"{P}/pianificazione/calcola", json={"modo": "avanti"})
        o = op(ST["OP1"])
        assert o["bloccato"] is True and o["data_inizio"] == mon2.isoformat()
        assert s.post(f"{P}/pianificazione/ordini/{ST['OP1']}/sblocca").json()["ok"]
        assert op(ST["OP1"])["bloccato"] is False
        # moving to a past date clamps to today
        r = s.post(f"{P}/pianificazione/ordini/{ST['OP1']}/sposta", json={"data_inizio": (TODAY - timedelta(days=10)).isoformat()})
        assert r.status_code == 200 and r.json()["data_inizio"] >= TODAY.isoformat(), r.json()
        s.post(f"{P}/pianificazione/ordini/{ST['OP1']}/sblocca")

    # Reparto: not allowed on pianificato; inizia/dichiara; filter by centre
    def test_08_reparto(self):
        s = sess()
        o1 = ST["OP1"]
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/0/inizia", json={}).status_code == 400
        assert s.post(f"{P}/ordini/{o1}/stato/lanciato").json()["status"] == "lanciato"
        fs = s.get(f"{P}/reparto/fasi").json()
        assert {(x["op_id"], x["idx"]) for x in fs} >= {(o1, 0), (o1, 1), (o1, 2)} and all(x["op_id"] != ST["OP2"] for x in fs)
        f2 = s.get(f"{P}/reparto/fasi", params={"centro_id": ST["C2"]}).json()
        assert [x["idx"] for x in f2] == [2] and f2[0]["fase_precedente_aperta"] == "Taglio"
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/1/inizia", json={}).status_code == 400  # external
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/0/inizia", json={"operatore": "Mario"}).status_code == 200
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/0/inizia", json={}).status_code == 400
        o = op(o1)
        assert o["status"] == "in_corso" and o["fasi"][0]["stato"] == "in_lavorazione" and o["fasi"][0]["operatore"] == "Mario"
        fut = (TODAY + timedelta(days=1)).isoformat()
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/0/dichiara", json={"data": fut, "buoni": 1, "minuti": 1}).status_code == 400
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/0/dichiara", json={"data": TODAY.isoformat(), "minuti": 0}).status_code == 422
        r = s.post(f"{P}/reparto/ordini/{o1}/fasi/0/dichiara", json={"data": TODAY.isoformat(), "buoni": 10, "scarti": 1, "minuti": 100, "operatore": "Mario"})
        assert r.status_code == 200, r.text
        f = op(o1)["fasi"][0]
        assert f["stato"] == "sospesa" and f["buoni"] == 10 and f["scarti"] == 1 and f["minuti_effettivi"] == 100
        r = s.post(f"{P}/reparto/ordini/{o1}/fasi/0/dichiara", json={"data": TODAY.isoformat(), "buoni": 10, "minuti": 50})
        f = op(o1)["fasi"][0]
        assert f["stato"] == "completata" and f["buoni"] == 20 and f["minuti_effettivi"] == 150, f
        # explicit completa flag with partial buoni on C2
        r = s.post(f"{P}/reparto/ordini/{o1}/fasi/2/dichiara", json={"data": TODAY.isoformat(), "buoni": 5, "minuti": 30, "completa": True})
        assert r.status_code == 200 and op(o1)["fasi"][2]["stato"] == "completata"
        assert all(x["idx"] != 0 for x in s.get(f"{P}/reparto/fasi").json() if x["op_id"] == o1)

    # Terzi: CL doc, rientro > residuo 422, partial + full rientro -> rientrato + fase completata; costs in consuntivo
    def test_09_terzi_rientro(self):
        s = sess()
        o1 = ST["OP1"]
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/0/terzi", json={"data": TODAY.isoformat(), "quantita": 5}).status_code == 400  # not external
        r = s.post(f"{P}/reparto/ordini/{o1}/fasi/1/terzi", json={"data": TODAY.isoformat(), "quantita": 20, "note": "zinc"})
        assert r.status_code == 200, r.text
        cl = r.json()
        assert cl["numero_display"] == f"CL 1/{TODAY.year}" and cl["status"] == "aperto" and cl["fornitore"]["denominazione"] == "TEST_T134 Terzista" and cl["costo_pezzo"] == 2
        assert op(o1)["fasi"][1]["stato"] == "presso_terzi"
        assert s.post(f"{P}/reparto/ordini/{o1}/fasi/1/dichiara", json={"data": TODAY.isoformat(), "buoni": 1, "minuti": 1}).status_code == 400
        assert s.post(f"{P}/reparto/conto-lavoro/{cl['id']}/rientro", json={"data": TODAY.isoformat(), "buoni": 25}).status_code == 422
        r = s.post(f"{P}/reparto/conto-lavoro/{cl['id']}/rientro", json={"data": TODAY.isoformat(), "buoni": 10, "costo_unitario": 2})
        assert r.status_code == 200 and r.json()["status"] == "aperto" and r.json()["rientrata"] == 10, r.text
        assert op(o1)["fasi"][1]["stato"] == "presso_terzi"
        r = s.post(f"{P}/reparto/conto-lavoro/{cl['id']}/rientro", json={"data": TODAY.isoformat(), "buoni": 9, "scarti": 1, "costo_unitario": 2.5, "documento": "DDT 5"})
        assert r.status_code == 200 and r.json()["status"] == "rientrato" and len(r.json()["rientri"]) == 2, r.text
        assert s.post(f"{P}/reparto/conto-lavoro/{cl['id']}/rientro", json={"data": TODAY.isoformat(), "buoni": 1}).status_code == 422
        o = op(o1)
        f = o["fasi"][1]
        assert f["stato"] == "completata" and f["costo_terzi"] == 45 and f["buoni"] == 19 and f["scarti"] == 1, f
        cons = o["consuntivo"]
        # eff: 150 min * 60/h = 150 + C2 30 min * 30/h = 15 + terzi 45 = 210 ; std: Taglio 660 + E1 2*20 + Montaggio 120/60*30=60 -> 760
        assert cons["eff_lavorazioni"] == 210 and cons["std_lavorazioni"] == 760, cons
        lst = s.get(f"{P}/reparto/conto-lavoro").json()
        assert [x["id"] for x in lst] == [cl["id"]] and "_id" not in lst[0]
        pdf = s.get(f"{P}/reparto/conto-lavoro/{cl['id']}/pdf")
        assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
        txt = "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
        assert "Conto lavorazione" in txt and f"CL 1/{TODAY.year}" in txt and "TEST_T134 Terzista" in txt, txt[:500]
        assert sess("bogus").get(f"{P}/reparto/conto-lavoro").status_code == 404

    # Completed OP drops out of reparto; PDF scheda still OK (regression)
    def test_10_regression(self):
        s = sess()
        assert all(x["op_id"] != ST["OP1"] for x in s.get(f"{P}/reparto/fasi").json())
        pdf = s.get(f"{P}/ordini/{ST['OP1']}/pdf")
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        s.post(f"{API}/magazzino/movimenti", json={"article_id": ST["RM"], "tipo": "carico", "data": TODAY.isoformat(), "quantita": 100, "costo_unitario": 1, "causale": "Acquisto"})
        r = s.post(f"{P}/ordini/{ST['OP1']}/versa", json={"data": TODAY.isoformat(), "quantita": 20, "chiudi": True})
        assert r.status_code == 200 and r.json()["status"] in ("chiuso", "completato"), r.text
        v = s.get(f"{P}/pianificazione").json()
        assert ST["OP1"] not in {o["id"] for o in v["ordini"]}

    # Edge: invalid 'da' param must not 500
    def test_11_vista_bad_date(self):
        r = sess().get(f"{P}/pianificazione", params={"da": "bad"})
        assert r.status_code in (400, 422), (r.status_code, r.text[:200])

    # MRP with open OP + open supplier order events; no duplicate proposal
    def test_12_mrp_eventi(self):
        s = sess()
        o = s.post(f"{API}/ordini/fornitore", json={"data": TODAY.isoformat(), "party_id": ST["FORN"], "data_consegna": wd(TODAY, 3).isoformat(), "lines": [
            {"descrizione": "RM", "article_id": ST["RM"], "quantita": 7, "prezzo_unitario": 1, "aliquota": 22, "unita_misura": "PZ"}]})
        assert o.status_code == 200, o.text
        m = s.get(f"{P}/mrp").json()
        assert ST["PF"] not in {x["article_id"] for x in m["produrre"]}, m["produrre"]
        tipi_pf = [r["tipo"] for r in m["dettaglio"][ST["PF"]]["righe"]]
        assert "ordine_produzione" in tipi_pf, tipi_pf
        tipi_rm = [r["tipo"] for r in m["dettaglio"][ST["RM"]]["righe"]]
        assert "ordine_fornitore" in tipi_rm and "impegno_produzione" in tipi_rm, tipi_rm

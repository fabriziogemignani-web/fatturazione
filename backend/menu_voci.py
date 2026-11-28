MENU = [
    ("fatture", "Vendite", "Fatture emesse"), ("invio-sdi", "Vendite", "Invio massivo SDI"), ("registro", "Vendite", "Registro numerazione"), ("scadenzario", "Contabilità generale", "Scadenzario clienti"),
    ("comunicazioni", "Contabilità generale", "Comunicazioni ai clienti"), ("ddt", "Vendite", "Documenti di trasporto"), ("fatturazione-differita", "Vendite", "Fatturazione differita"),
    ("ordini-clienti", "Vendite", "Ordini clienti"), ("ordini-fornitori", "Acquisti", "Ordini fornitori"), ("bem", "Acquisti", "Entrate merce (BEM)"),
    ("riba", "Contabilità generale", "Effetti Ri.Ba."),
    ("registrazione-veloce", "Contabilità generale", "Registrazione veloce documenti"), ("cespiti", "Contabilità generale", "Cespiti e ammortamenti"),
    ("passive", "Acquisti", "Fatture ricevute"), ("scadenzario-fornitori", "Contabilità generale", "Scadenzario fornitori"),
    ("pagamenti-fornitori", "Acquisti", "Pagamenti fornitori"),
    ("stampe-fiscali", "Fisco e IVA", "Stampe fiscali (registri IVA e libro giornale)"), ("consulente-ia", "Contabilità generale", "Consulente IA"),
    ("liquidazione-iva", "Fisco e IVA", "Liquidazione IVA e F24"), ("bolli-virtuali", "Fisco e IVA", "Bolli virtuali"), ("storico-f24", "Fisco e IVA", "Storico versamenti F24"), ("codici-tributo", "Fisco e IVA", "Codici tributo"), ("ritenute", "Fisco e IVA", "Ritenute d'acconto"), ("corrispettivi", "Fisco e IVA", "Corrispettivi"),
    ("esportazione", "Fisco e IVA", "Export commercialista"), ("conservazione", "Fisco e IVA", "Conservazione documenti"),
    ("prima-nota", "Contabilità generale", "Prima nota e giornale"), ("mastrini", "Contabilità generale", "Schede contabili"),
    ("ratei-risconti", "Contabilità generale", "Ratei e risconti"), ("carte", "Contabilità generale", "Estratto conto carte"), ("bilancio", "Contabilità generale", "Bilancio di verifica"), ("chiusura", "Contabilità generale", "Chiusura esercizio"),
    ("piano-conti", "Contabilità generale", "Piano dei conti e tabelle"),
    ("riconciliazione", "Tesoreria", "Riconciliazione bancaria"), ("previsione-cassa", "Tesoreria", "Previsione di cassa"),
    ("situazione-finanziaria", "Tesoreria", "Situazione finanziaria"), ("rateizzazioni", "Tesoreria", "Rateizzazioni fiscali"),
    ("finanziamenti", "Tesoreria", "Finanziamenti e leasing"),
    ("magazzino", "Magazzino", "Giacenze e movimenti"),
    ("porto-mappa", "Porto turistico", "Mappa posti barca"), ("porto-planning", "Porto turistico", "Planning ormeggi"),
    ("porto-contratti", "Porto turistico", "Contratti di ormeggio"), ("porto-transiti", "Porto turistico", "Transiti"),
    ("porto-barche", "Porto turistico", "Barche e armatori"), ("porto-config", "Porto turistico", "Configurazione porto"),
    ("produzione", "Produzione", "Ordini di produzione"), ("distinte-base", "Produzione", "Distinte base e cicli"), ("centri-lavoro", "Produzione", "Centri di lavoro"), ("mrp", "Produzione", "Fabbisogno materiali (MRP)"),
    ("pianificazione", "Produzione", "Pianificazione e carico centri"), ("reparto", "Produzione", "Avanzamento reparto e terzisti"),
    ("anagrafiche", "Anagrafiche", "Clienti e fornitori"), ("articoli", "Anagrafiche", "Articoli e servizi"),
    ("arch-carica", "Archivio fatture", "Carica fatture"), ("arch-attive", "Archivio fatture", "Fatture attive archiviate"),
    ("arch-passive", "Archivio fatture", "Fatture passive archiviate"), ("arch-anagrafiche", "Archivio fatture", "Clienti e fornitori archivio"),
]
MENU_IDS = {m[0] for m in MENU}
MENU_LABEL = {m[0]: m[2] for m in MENU}

_SIMPLE = {"registro": "registro", "scadenzario": "scadenzario", "scadenzario-passivo": "scadenzario-fornitori",
           "registro-iva-vendite": "stampe-fiscali", "registro-iva-acquisti": "stampe-fiscali", "stampe-fiscali": "stampe-fiscali",
           "liquidazione-iva": "liquidazione-iva", "corrispettivi": "corrispettivi", "export": "esportazione", "magazzino": "magazzino", "comunicazioni": "comunicazioni", "ritenute": "ritenute", "conservazione": "conservazione", "riba": "riba", "pagamenti-fornitori": "pagamenti-fornitori", "bolli": "bolli-virtuali", "invio-sdi": "invio-sdi", "f24-storico": "storico-f24", "codici-tributo": "codici-tributo", "reg-veloce": "registrazione-veloce", "situazione-finanziaria": "situazione-finanziaria", "rateizzazioni": "rateizzazioni", "rateizzazioni-avvisi": "rateizzazioni", "finanziamenti": "finanziamenti", "cespiti": "cespiti", "ordini-proposte": "ordini-fornitori"}
_COGE = {"registrazioni": "prima-nota", "rigenera": "prima-nota", "mastrino": "mastrini", "bilancio": "bilancio", "chiusura": "chiusura",
         "liquidazioni": "liquidazione-iva", "saldaconto": "prima-nota", "ratei": "ratei-risconti"}


def menu_for(method: str, path: str):
    p = path.removeprefix("/api/").split("/")
    s0, s1 = p[0], (p[1] if len(p) > 1 else "")
    if s0 in _SIMPLE:
        return _SIMPLE[s0]
    if s0 == "ddt":
        return "fatturazione-differita" if s1 == "fatturazione" else "ddt"
    if s0 == "ordini":
        return "ordini-clienti" if s1 == "cliente" else "ordini-fornitori"
    if s0 == "bem":
        return "bem"
    if s0 == "produzione":
        if method == "GET" and s1 in ("distinte", "centri"):
            return None
        return {"distinte": "distinte-base", "centri": "centri-lavoro", "mrp": "mrp", "pianificazione": "pianificazione", "reparto": "reparto"}.get(s1, "produzione")
    if s0 == "porto":
        if s1 in ("mappa", "planning"):
            return "porto-" + s1
        if s1 == "piantina":
            return "porto-mappa" if method == "GET" else "porto-config"
        if method == "GET" and s1 in ("config", "pontili", "posti", "barche", "prezzo"):
            return None
        return {"contratti": "porto-contratti", "rate": "porto-contratti", "transiti": "porto-transiti", "barche": "porto-barche"}.get(s1, "porto-config")
    if s0 == "invoices":
        return None if "pagamenti" in p else "fatture"
    if s0 == "clienti":
        return "scadenzario"
    if s0 == "passive":
        return None if "pagamenti" in p else "passive"
    if s0 == "contabilita":
        return _COGE.get(s1) or ("piano-conti" if method != "GET" else None)
    if s0 == "banca":
        return "previsione-cassa" if s1 == "previsione" else "riconciliazione"
    if s0 in ("parties", "articles") and method != "GET":
        return "anagrafiche" if s0 == "parties" else "articoli"
    if s0 == "archivio":
        return {"upload": "arch-carica", "anagrafiche": "arch-anagrafiche"}.get(s1)
    return None


def menu_off(comp: dict, user: dict) -> set:
    off = set(comp.get("menu_off") or [])
    if (user or {}).get("role") != "admin":
        off |= set(user.get("menu_off") or [])
    return off

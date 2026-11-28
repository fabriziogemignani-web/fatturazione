import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AvvisoSistema } from "@/components/AvvisoSistema";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import Layout from "@/components/Layout";
import Login from "@/pages/Login";
import Pending from "@/pages/Pending";
import Dashboard from "@/pages/Dashboard";
import Invoices from "@/pages/Invoices";
import InvoiceEditor from "@/pages/InvoiceEditor";
import InvoicePrint from "@/pages/InvoicePrint";
import Parties from "@/pages/Parties";
import Settings from "@/pages/Settings";
import Users from "@/pages/Users";
import Articles from "@/pages/Articles";
import Companies from "@/pages/Companies";
import Registro from "@/pages/Registro";
import Scadenzario from "@/pages/Scadenzario";
import Passive from "@/pages/Passive";
import PassiveDetail from "@/pages/PassiveDetail";
import LiquidazioneIva from "@/pages/LiquidazioneIva";
import Ritenute from "@/pages/Ritenute";
import Conservazione from "@/pages/Conservazione";
import Ddt from "@/pages/Ddt";
import Riba from "@/pages/Riba";
import BolliVirtuali from "@/pages/BolliVirtuali";
import StoricoF24 from "@/pages/StoricoF24";
import Guida from "@/pages/Guida";
import InvioSdi from "@/pages/InvioSdi";
import CodiciTributo from "@/pages/CodiciTributo";
import PagamentiFornitori from "@/pages/PagamentiFornitori";
import Ordini from "@/pages/Ordini";
import Bem from "@/pages/Bem";
import Produzione from "@/pages/Produzione";
import DistinteBase from "@/pages/DistinteBase";
import CentriLavoro from "@/pages/CentriLavoro";
import Mrp from "@/pages/Mrp";
import Pianificazione from "@/pages/Pianificazione";
import Reparto from "@/pages/Reparto";
import DdtEditor from "@/pages/DdtEditor";
import FatturazioneDifferita from "@/pages/FatturazioneDifferita";
import FirmaDdtPublic from "@/pages/FirmaDdtPublic";
import Importazione from "@/pages/Importazione";
import Esportazione from "@/pages/Esportazione";
import Riconciliazione from "@/pages/Riconciliazione";
import PrevisioneCassa from "@/pages/PrevisioneCassa";
import SituazioneFinanziaria from "@/pages/SituazioneFinanziaria";
import Rateizzazioni from "@/pages/Rateizzazioni";
import Finanziamenti from "@/pages/Finanziamenti";
import Cespiti from "@/pages/contabilita/Cespiti";
import Magazzino from "@/pages/Magazzino";
import Corrispettivi from "@/pages/Corrispettivi";
import PrimaNota from "@/pages/contabilita/PrimaNota";
import RegistrazioneVeloce from "@/pages/contabilita/RegistrazioneVeloce";
import Mastrini from "@/pages/contabilita/Mastrini";
import Bilancio from "@/pages/contabilita/Bilancio";
import RateiRisconti from "@/pages/contabilita/RateiRisconti";
import PianoConti from "@/pages/contabilita/PianoConti";
import Chiusura from "@/pages/contabilita/Chiusura";
import EstrattoCarte from "@/pages/contabilita/EstrattoCarte";
import StampeFiscali from "@/pages/StampeFiscali";
import ConsulenteIA from "@/pages/ConsulenteIA";
import PagamentoEsito from "@/pages/PagamentoEsito";
import PortoMappa from "@/pages/porto/PortoMappa";
import PortoPlanning from "@/pages/porto/PortoPlanning";
import PortoContratti from "@/pages/porto/PortoContratti";
import PortoTransiti from "@/pages/porto/PortoTransiti";
import PortoBarche from "@/pages/porto/PortoBarche";
import PortoConfig from "@/pages/porto/PortoConfig";
import Comunicazioni from "@/pages/Comunicazioni";
import ArchDashboard from "@/pages/archivio/ArchDashboard";
import ArchUpload from "@/pages/archivio/ArchUpload";
import ArchInvoices from "@/pages/archivio/ArchInvoices";
import ArchInvoiceDetail from "@/pages/archivio/ArchInvoiceDetail";
import ArchAnagrafiche from "@/pages/archivio/ArchAnagrafiche";
import ArchAnagraficaDetail from "@/pages/archivio/ArchAnagraficaDetail";
import { CompanyGate } from "@/components/CompanyGate";
import ForgotPassword from "@/pages/ForgotPassword";
import ResetPassword from "@/pages/ResetPassword";
import RegistroAttivita from "@/pages/RegistroAttivita";
import ControlloCoerenza from "@/pages/contabilita/ControlloCoerenza";

const Loader = () => (
  <div className="min-h-screen grid place-items-center text-slate-500 text-sm" data-testid="app-loading">Caricamento…</div>
);

const Protected = ({ children, admin }) => {
  const { user, loading } = useAuth();
  if (loading) return <Loader />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.status !== "approved") return <Pending />;
  if (admin && user.role !== "admin") return <Navigate to="/dashboard" replace />;
  return children;
};

const inLayout = (el, admin) => (
  <Protected admin={admin}>
    <CompanyGate>
      <Layout>{el}</Layout>
    </CompanyGate>
  </Protected>
);

function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/firma-ddt/:token" element={<FirmaDdtPublic />} />
      <Route path="/password-dimenticata" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/articoli" element={inLayout(<Articles />)} />
      <Route path="/dashboard" element={inLayout(<Dashboard />)} />
      <Route path="/fatture" element={inLayout(<Invoices />)} />
      <Route path="/fatture/nuova" element={inLayout(<InvoiceEditor />)} />
      <Route path="/fatture/:id" element={inLayout(<InvoiceEditor />)} />
      <Route path="/fatture/:id/stampa" element={<Protected><CompanyGate><InvoicePrint /></CompanyGate></Protected>} />
      <Route path="/scadenzario" element={inLayout(<Scadenzario key="att" />)} />
      <Route path="/scadenzario-fornitori" element={inLayout(<Scadenzario key="pas" passive />)} />
      <Route path="/registro-iva-acquisti" element={<Navigate to="/stampe-fiscali" replace />} />
      <Route path="/registro-iva-vendite" element={<Navigate to="/stampe-fiscali" replace />} />
      <Route path="/stampe-fiscali" element={inLayout(<StampeFiscali />)} />
      <Route path="/consulente-ia" element={inLayout(<ConsulenteIA />)} />
      <Route path="/payment/success" element={inLayout(<PagamentoEsito />)} />
      <Route path="/payment/cancel" element={inLayout(<PagamentoEsito annullato />)} />
      <Route path="/porto/mappa" element={inLayout(<PortoMappa />)} />
      <Route path="/porto/planning" element={inLayout(<PortoPlanning />)} />
      <Route path="/porto/contratti" element={inLayout(<PortoContratti />)} />
      <Route path="/porto/transiti" element={inLayout(<PortoTransiti />)} />
      <Route path="/porto/barche" element={inLayout(<PortoBarche />)} />
      <Route path="/porto/configurazione" element={inLayout(<PortoConfig />)} />
      <Route path="/liquidazione-iva" element={inLayout(<LiquidazioneIva />)} />
      <Route path="/ritenute" element={inLayout(<Ritenute />)} />
      <Route path="/conservazione" element={inLayout(<Conservazione />)} />
      <Route path="/ddt" element={inLayout(<Ddt />)} />
      <Route path="/riba" element={inLayout(<Riba />)} />
      <Route path="/bolli-virtuali" element={inLayout(<BolliVirtuali />)} />
      <Route path="/storico-f24" element={inLayout(<StoricoF24 />)} />
      <Route path="/guida" element={inLayout(<Guida />)} />
      <Route path="/invio-sdi" element={inLayout(<InvioSdi />)} />
      <Route path="/codici-tributo" element={inLayout(<CodiciTributo />)} />
      <Route path="/pagamenti-fornitori" element={inLayout(<PagamentiFornitori />)} />
      <Route path="/ordini-clienti" element={inLayout(<Ordini tipo="cliente" key="cliente" />)} />
      <Route path="/ordini-fornitori" element={inLayout(<Ordini tipo="fornitore" key="fornitore" />)} />
      <Route path="/bem" element={inLayout(<Bem />)} />
      <Route path="/produzione" element={inLayout(<Produzione />)} />
      <Route path="/produzione/distinte" element={inLayout(<DistinteBase />)} />
      <Route path="/produzione/centri" element={inLayout(<CentriLavoro />)} />
      <Route path="/produzione/mrp" element={inLayout(<Mrp />)} />
      <Route path="/produzione/pianificazione" element={inLayout(<Pianificazione />)} />
      <Route path="/produzione/reparto" element={inLayout(<Reparto />)} />
      <Route path="/ddt/nuovo" element={inLayout(<DdtEditor />)} />
      <Route path="/ddt/:id" element={inLayout(<DdtEditor />)} />
      <Route path="/fatturazione-differita" element={inLayout(<FatturazioneDifferita />)} />
      <Route path="/esportazione" element={inLayout(<Esportazione />)} />
      <Route path="/riconciliazione" element={inLayout(<Riconciliazione />)} />
      <Route path="/previsione-cassa" element={inLayout(<PrevisioneCassa />)} />
      <Route path="/situazione-finanziaria" element={inLayout(<SituazioneFinanziaria />)} />
      <Route path="/rateizzazioni" element={inLayout(<Rateizzazioni />)} />
      <Route path="/finanziamenti" element={inLayout(<Finanziamenti />)} />
      <Route path="/magazzino" element={inLayout(<Magazzino />)} />
      <Route path="/corrispettivi" element={inLayout(<Corrispettivi />)} />
      <Route path="/contabilita/prima-nota" element={inLayout(<PrimaNota />)} />
      <Route path="/contabilita/registrazione-veloce" element={inLayout(<RegistrazioneVeloce />)} />
      <Route path="/contabilita/cespiti" element={inLayout(<Cespiti />)} />
      <Route path="/contabilita/mastrini" element={inLayout(<Mastrini />)} />
      <Route path="/contabilita/bilancio" element={inLayout(<Bilancio />)} />
      <Route path="/contabilita/ratei-risconti" element={inLayout(<RateiRisconti />)} />
      <Route path="/contabilita/piano-conti" element={inLayout(<PianoConti />)} />
      <Route path="/contabilita/chiusura" element={inLayout(<Chiusura />)} />
      <Route path="/contabilita/carte" element={inLayout(<EstrattoCarte />)} />
      <Route path="/comunicazioni" element={inLayout(<Comunicazioni />)} />
      <Route path="/archivio" element={inLayout(<ArchDashboard />)} />
      <Route path="/archivio/carica" element={inLayout(<ArchUpload />)} />
      <Route path="/archivio/fatture/:id" element={inLayout(<ArchInvoiceDetail />)} />
      <Route path="/archivio/anagrafiche" element={inLayout(<ArchAnagrafiche />)} />
      <Route path="/archivio/anagrafiche/:id" element={inLayout(<ArchAnagraficaDetail />)} />
      <Route path="/archivio/:tipo" element={inLayout(<ArchInvoices />)} />
      <Route path="/passive" element={inLayout(<Passive />)} />
      <Route path="/passive/:id" element={inLayout(<PassiveDetail />)} />
      <Route path="/registro" element={inLayout(<Registro />)} />
      <Route path="/aziende" element={inLayout(<Companies />, true)} />
      <Route path="/anagrafiche" element={inLayout(<Parties />)} />
      <Route path="/impostazioni" element={inLayout(<Settings />)} />
      <Route path="/utenti" element={inLayout(<Users />, true)} />
      <Route path="/registro-attivita" element={inLayout(<RegistroAttivita />, true)} />
      <Route path="/contabilita/controllo-coerenza" element={inLayout(<ControlloCoerenza />)} />
      <Route path="/importazione" element={inLayout(<Importazione />, true)} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRouter />
        <Toaster position="bottom-right" richColors />
        <AvvisoSistema />
      </AuthProvider>
    </BrowserRouter>
  );
}

export const ModoSwitch = ({ modo, onChange }) => (
  <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs font-semibold" data-testid="modo-switch">
    {[["avanti", "In avanti da oggi"], ["indietro", "All'indietro dalla consegna"]].map(([k, l]) => (
      <button key={k} type="button" onClick={() => onChange(k)} className={`rounded-md px-3 py-1.5 transition-colors ${modo === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`} data-testid={`modo-${k}`}>{l}</button>
    ))}
  </div>
);

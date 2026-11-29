import { useEffect, useState } from "react";
import { Label } from "./ui/label";
import { fieldCommit } from "../lib/moduleDims";
import { t } from "../lib/i18n";

// `validate` (opcional, DEV-023): si el valor no es válido no se confirma; el campo conserva lo escrito y muestra el
// aviso. Sin `validate`, el comportamiento es el de siempre.
export const NumField = ({ label, value, onCommit, testId, suffix = "mm", step = 1, min, disabled, hint, validate }) => {
  const [v, setV] = useState(value ?? "");
  const [error, setError] = useState(null);
  useEffect(() => { setV(value ?? ""); setError(null); }, [value]);
  const commit = () => {
    const r = fieldCommit(v, value, validate);
    if (r.action === "error") { setError(r.error); return; }
    setError(null);
    if (r.action === "commit") onCommit(r.value);
  };
  const errId = testId ? `${testId}-error` : undefined;
  return (
    <div>
      {label && <Label className="text-xs text-slate-600">{label}</Label>}
      <div className="relative mt-1">
        <input type="number" inputMode="decimal" step={step} min={min} disabled={disabled} data-testid={testId} value={v}
          aria-invalid={error ? true : undefined} aria-describedby={error ? errId : undefined}
          onChange={(e) => setV(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
          className={`h-10 w-full rounded-lg border bg-white px-3 pr-10 font-mono text-sm focus:outline-none focus:ring-2 disabled:bg-slate-50 ${error ? "border-red-500 focus:ring-red-500" : "focus:ring-[var(--mc-chestnut)]"}`} />
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[11px] text-slate-400">{suffix}</span>
      </div>
      {error && <p id={errId} role="alert" className="mt-0.5 text-[11px] text-red-700" data-testid={errId}>{error} {t("No se guarda hasta corregirlo; el diseño mantiene la última medida válida.")}</p>}
      {hint && <p className="mt-0.5 text-[11px] text-slate-500">{hint}</p>}
    </div>
  );
};

export const SelectField = ({ label, value, onChange, options, testId, allowEmpty }) => (
  <div>
    {label && <Label className="text-xs text-slate-600">{label}</Label>}
    <select data-testid={testId} value={value ?? ""} onChange={(e) => onChange(e.target.value || null)}
      className="mt-1 h-10 w-full rounded-lg border bg-white px-3 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--mc-chestnut)]">
      {allowEmpty && <option value="">{allowEmpty}</option>}
      {options.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
    </select>
  </div>
);

export const TextField = ({ label, value, onCommit, testId, area, placeholder }) => {
  const [v, setV] = useState(value ?? "");
  useEffect(() => { setV(value ?? ""); }, [value]);
  const Cmp = area ? "textarea" : "input";
  return (
    <div>
      {label && <Label className="text-xs text-slate-600">{label}</Label>}
      <Cmp data-testid={testId} value={v} placeholder={placeholder} onChange={(e) => setV(e.target.value)} onBlur={() => v !== (value ?? "") && onCommit(v)}
        className={`mt-1 w-full rounded-lg border bg-white px-3 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--mc-chestnut)] ${area ? "min-h-[80px] py-2" : "h-10"}`} />
    </div>
  );
};

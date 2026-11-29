import { LANGUAGES, setLang, t } from "../lib/i18n";
import { useLang } from "../lib/useLang";

/**
 * Selector de idioma (DEV-028). `scope`: "app" (aplicación) o "portal" (portal del cliente, preferencia independiente).
 * La elección se guarda en este dispositivo.
 */
export const LanguageSwitch = ({ scope = "app", className = "" }) => {
  const lang = useLang();
  return (
    <div role="group" aria-label={t("Idioma")} className={`flex rounded-full border bg-white p-0.5 text-[11px] ${className}`} data-testid={`lang-switch-${scope}`}>
      {Object.entries(LANGUAGES).map(([code, l]) => (
        <button key={code} type="button" lang={code} title={l.label} aria-pressed={lang === code} onClick={() => setLang(code, { scope })}
          data-testid={`lang-${code}`}
          className={`rounded-full px-2 py-0.5 font-medium ${lang === code ? "bg-[var(--mc-ink)] text-white" : "text-slate-600 hover:bg-[var(--mc-chestnut-soft)]"}`}>
          {l.short}
        </button>
      ))}
    </div>
  );
};

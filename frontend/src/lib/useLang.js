import { useSyncExternalStore } from "react";
import { getLang, subscribeLang } from "./i18n";

/** Idioma activo; el componente se vuelve a dibujar cuando cambia (DEV-028). */
export const useLang = () => useSyncExternalStore(subscribeLang, getLang, getLang);

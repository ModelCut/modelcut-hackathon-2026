/**
 * Perfil de cálculo y reglas efectivas que devuelve el backend (paso 1.6). Solo lee y da formato.
 *
 * No calcula ni decide la precedencia de las reglas: el backend devuelve, para los proyectos con perfil nuevo,
 * `compute.modules[].effective_rules[clave] = { value, source }` con el valor que el motor usó y su origen.
 * Los proyectos antiguos no traen `effective_rules` ni `calc_profile`: se calculan con el perfil original.
 */
import { t } from "./i18n.js";

export const LEGACY_PROFILE = "emergent-v1";

export const PROFILE_LABELS = {
  "emergent-v1": "cálculo original",
  "ref-2026-11": "reglas del carpintero de referencia (nov. 2026)",
};

export const RULE_SOURCE_LABELS = {
  module: "ajuste del módulo",
  catalog: "catálogo de herrajes",
  company: "configuración de la empresa",
  profile: "perfil de cálculo",
  engine: "valor del motor",
};

/** Perfil con el que el backend calculó el proyecto. Sin `calc_profile`: el original. */
export function projectProfile(compute) {
  const name = compute?.calc_profile || LEGACY_PROFILE;
  return { name, label: PROFILE_LABELS[name] ? t(PROFILE_LABELS[name]) : name };
}

/** Regla efectiva de un módulo, o null si el backend no la devuelve (proyectos antiguos). */
export function effectiveRule(modCompute, key) {
  const e = modCompute?.effective_rules?.[key];
  if (!e || e.value === undefined || e.value === null) return null;
  return { value: e.value, source: e.source, sourceLabel: RULE_SOURCE_LABELS[e.source] ? t(RULE_SOURCE_LABELS[e.source]) : e.source };
}

/** Texto de ayuda bajo un campo: «Valor efectivo · origen: perfil de cálculo». */
export function effectiveHint(rule) {
  return rule ? t("Valor efectivo · origen: {source}", { source: rule.sourceLabel }) : undefined;
}

import type { RiskLevel, Severity } from "@/lib/types";

const CATEGORY_VAR: Record<string, string> = {
  exchange: "--cat-exchange",
  defi: "--cat-defi",
  bridge: "--cat-bridge",
  mixer: "--cat-mixer",
  sanctioned: "--cat-sanctioned",
  scam: "--cat-scam",
  other: "--cat-unknown",
  unknown: "--cat-unknown",
};

const SEVERITY_VAR: Record<Severity, string> = {
  critical: "--sev-critical",
  high: "--sev-high",
  medium: "--sev-medium",
};

const RISK_VAR: Record<RiskLevel, string> = {
  sanctioned: "--cat-sanctioned",
  high: "--sev-high",
  medium: "--sev-medium",
  low: "--ok",
  unknown: "--cat-unknown",
};

export function categoryColorVar(category: string): string {
  return CATEGORY_VAR[category] ?? CATEGORY_VAR.unknown;
}

export function severityColorVar(severity: Severity): string {
  return SEVERITY_VAR[severity];
}

export function riskColorVar(risk: RiskLevel): string {
  return RISK_VAR[risk];
}

export function cssVar(name: string): string {
  return `var(${name})`;
}

export const RISK_LABEL: Record<RiskLevel, string> = {
  sanctioned: "Sanctioned",
  high: "High risk",
  medium: "Medium risk",
  low: "Low risk",
  unknown: "Unknown",
};

export const CATEGORY_LABEL: Record<string, string> = {
  exchange: "Exchange",
  defi: "DeFi",
  bridge: "Bridge",
  mixer: "Mixer",
  sanctioned: "Sanctioned",
  scam: "Scam",
  other: "Other",
  unknown: "Unknown",
};

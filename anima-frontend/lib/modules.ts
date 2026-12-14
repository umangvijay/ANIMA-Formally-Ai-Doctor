export type ModuleId = "ascula" | "agentos" | "resume";

export interface ModuleDef {
  id: ModuleId;
  dockName: string;
  dockSub: string;
  eyebrow: string;
  title: string;
  tags: string[];
  para: string;
  facts: { k: string; v: string }[];
  featLabel: string;
  features: string[];
  meta: string;
  cta: string;
}

export const MODULES: Record<ModuleId, ModuleDef> = {
  ascula: {
    id: "ascula",
    dockName: "AUSCULA",
    dockSub: "Heart",
    eyebrow: "AUSCULA · THE AI DOCTOR",
    title: "The doctor who listens.",
    tags: ["LISTEN", "ANALYZE", "EXPLAIN"],
    para: "Describe what you feel in plain words, or upload any report — blood panels, scans, prescriptions. Auscula answers with structured, cited medical information, joins it into trends against your history, and tells you exactly when to see a professional.",
    facts: [
      { k: "Resting pulse", v: "72 BPM" },
      { k: "Report markers", v: "35+ extracted" },
      { k: "Live evidence", v: "WHO · FDA · PubMed" },
      { k: "Gate", v: "HUMAN-APPROVED" },
    ],
    featLabel: "Module features",
    features: ["Symptom chat", "Any-report analysis", "Trends", "Crisis protocol"],
    meta: "3 TIERS · CITED ANSWERS · PRIVACY FIRST",
    cta: "OPEN AUSCULA →",
  },
  agentos: {
    id: "agentos",
    dockName: "AGENT OS",
    dockSub: "Nerves",
    eyebrow: "AGENT OS · THE AUTONOMIC FLOOR",
    title: "Agents that run while you sleep.",
    tags: ["AUTOMATE", "FORGE", "WITNESS"],
    para: "Automation like a nervous system: describe an outcome and the planner wires a DAG of tasks along nerve paths. If a tool doesn't exist, the MCP factory forges it, probes it live and registers it mid-run. Reflexes act; anything deliberate waits for your stamp.",
    facts: [
      { k: "Agents on path", v: "7 ACTIVE" },
      { k: "Tools forged", v: "23 MCP" },
      { k: "Runs today", v: "142" },
      { k: "Gate", v: "HUMAN-IN-LOOP" },
    ],
    featLabel: "Module features",
    features: ["MCP factory", "DAG orchestrator", "Action timeline", "Approval gates"],
    meta: "DURABLE RUNS · RESUME FROM CRASH · AUDIT SEALED",
    cta: "OPEN AGENT OS →",
  },
  resume: {
    id: "resume",
    dockName: "ATELIER",
    dockSub: "Cortex",
    eyebrow: "ATELIER · THE SHAPE OF YOU",
    title: "Your career, remembered.",
    tags: ["RANK", "PRUNE", "PRESENT"],
    para: "The cortex keeps every role you have held. The atelier scans your resume against a job description, ranks the match, tailors it from your own notes and hands it back as a clean HTML or PDF document — growth rings made readable.",
    facts: [
      { k: "Match rank", v: "ATS-SCORED" },
      { k: "Tailor time", v: "~3 s" },
      { k: "Formats", v: "HTML · PDF" },
      { k: "Gate", v: "HUMAN-APPROVED" },
    ],
    featLabel: "Module features",
    features: ["Resume ranker", "ATS scan", "AI tailor", "Download"],
    meta: "12 LANGUAGES · LOCAL-FIRST · NOTHING LEAVES UNASKED",
    cta: "OPEN THE ATELIER →",
  },
};

export const MODULE_ORDER: ModuleId[] = ["ascula", "agentos", "resume"];

/** Camera destinations per selection (world coordinates). */
export const CAMERA_VIEWS: Record<
  ModuleId | "overview",
  { pos: [number, number, number]; target: [number, number, number] }
> = {
  overview: { pos: [0, 0.6, 13], target: [0.4, 0, 0] },
  ascula: { pos: [3.4, 0.7, 5.6], target: [1.7, -0.4, 0.2] },
  agentos: { pos: [1.6, 1.4, 5.2], target: [-0.6, 0.2, -0.6] },
  resume: { pos: [-3.2, 2.3, -0.2], target: [-5.4, 1.6, -5.2] },
};

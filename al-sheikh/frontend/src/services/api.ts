export interface CaseContext {
  case_type: string;
  geographic_scope: string;
  community: string;
  location_desc?: string;
  severity: string;
  urgency: string;
}

export interface Question {
  fact_key: string;
  question_text: string;
  question_type: "yes_no" | "single_choice" | "multiple_choice" | "text" | "numeric";
  explanation?: string;
  options?: Array<{ value: string; label_ar: string }>;
}

export interface Recommendation {
  recommendation_id: string;
  recommendation_type: string;
  confidence: number;
  supporting_rules: string[];
  supporting_sources: string[];
  blocked_by?: string | null;
  explanation: string;
  safety_status: string;
  review_required: boolean;
}

export interface HumanReview {
  status: string;
  unresolved_issues: string[];
  missing_facts: string[];
  conflicting_evidence: any[];
  required_documentation: string[];
}

export interface ConsultationState {
  id: number;
  case_context: CaseContext;
  answers: Record<string, any>;
  current_question: Question | null;
  safety_status: string;
  inference_status: string;
  recommendation: Recommendation | null;
  human_review: HumanReview | null;
  conflicts: any[];
  explanation_trace: any | null;
  knowledge_version: string;
}

export interface CustomKnowledge {
  id: number;
  reference_name?: string;
  geographic_scope?: string;
  community_scope?: string;
  description: string;
  conditions_of_application: string;
  exceptions?: any[];
  agreement_level: string;
  documentation_notes?: string;
  evidence_level: string;
  verification_status?: string;
  historical_period?: string;
  documentation_confidence: number;
  reviewer?: string;
  review_date?: string;
  conflicting_sources?: string[];
  legal_classification?: string;
  religious_classification?: string;
  notes?: string;
  provenance?: any[];
}

export interface KnowledgeSource {
  id: number;
  title: string;
  author: string;
  institution?: string;
  year?: number;
  publisher?: string;
  publication_type?: string;
  location?: string;
  language: string;
  url?: string;
  physical_reference?: string;
  reliability_classification: string;
  verification_status: string;
  notes?: string;
}

export interface KnowledgeRule {
  id: string;
  custom_id: number;
  logic_json: any;
  is_active: boolean;
}

export interface KnowledgeVersion {
  id: number;
  semver: string;
  released_at: string;
  metadata?: any;
}

const API_BASE_URL = "http://localhost:8000/api/v1";

export const api = {
  async startConsultation(payload: {
    case_type: string;
    geographic_scope: string;
    community: string;
    location_desc?: string;
    severity: string;
    urgency: string;
  }): Promise<ConsultationState> {
    const response = await fetch(`${API_BASE_URL}/consultations/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      throw new Error("Failed to start consultation session");
    }
    return response.json();
  },

  async submitAnswer(id: number, questionKey: string, value: any): Promise<ConsultationState> {
    const response = await fetch(`${API_BASE_URL}/consultations/${id}/answer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_key: questionKey, value }),
    });
    if (!response.ok) {
      throw new Error("Failed to submit answer");
    }
    return response.json();
  },

  async getConsultation(id: number): Promise<ConsultationState> {
    const response = await fetch(`${API_BASE_URL}/consultations/${id}`);
    if (!response.ok) {
      throw new Error("Failed to retrieve consultation details");
    }
    return response.json();
  },

  async listConsultations(): Promise<ConsultationState[]> {
    const response = await fetch(`${API_BASE_URL}/consultations`);
    if (!response.ok) {
      throw new Error("Failed to retrieve cases history");
    }
    return response.json();
  },
};

export async function fetchCustoms(evidenceLevel?: string, geographicScope?: string): Promise<CustomKnowledge[]> {
  const params = new URLSearchParams();
  if (evidenceLevel) params.append("evidence_level", evidenceLevel);
  if (geographicScope) params.append("geographic_scope", geographicScope);

  const res = await fetch(`${API_BASE_URL}/kb/customs?${params.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch custom knowledge entries");
  return res.json();
}

export async function fetchCustomDetail(id: number): Promise<CustomKnowledge> {
  const res = await fetch(`${API_BASE_URL}/kb/customs/${id}`);
  if (!res.ok) throw new Error(`Failed to fetch custom detail for ${id}`);
  return res.json();
}

export async function fetchSources(reliability?: string, verification?: string): Promise<KnowledgeSource[]> {
  const params = new URLSearchParams();
  if (reliability) params.append("reliability_classification", reliability);
  if (verification) params.append("verification_status", verification);

  const res = await fetch(`${API_BASE_URL}/kb/sources?${params.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch sources");
  return res.json();
}

export async function fetchRules(isActive?: boolean): Promise<KnowledgeRule[]> {
  const params = new URLSearchParams();
  if (isActive !== undefined) params.append("is_active", String(isActive));

  const res = await fetch(`${API_BASE_URL}/kb/rules?${params.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch rules");
  return res.json();
}

export async function fetchVersions(): Promise<KnowledgeVersion[]> {
  const res = await fetch(`${API_BASE_URL}/kb/versions`);
  if (!res.ok) throw new Error("Failed to fetch knowledge versions");
  return res.json();
}

export async function previewPackage(packageData: any): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/kb/preview-import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(packageData),
  });
  if (!res.ok) throw new Error("Failed to preview package");
  return res.json();
}

export async function importPackage(packageData: any, approved: boolean = true): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/kb/import?approved=${approved}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(packageData),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to import package");
  }
  return res.json();
}

export async function exportPackage(semver: string): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/kb/export?semver=${encodeURIComponent(semver)}`);
  if (!res.ok) throw new Error("Failed to export package");
  return res.json();
}

export async function validatePackage(packageData: any): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/kb/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(packageData),
  });
  if (!res.ok) throw new Error("Failed to validate package");
  return res.json();
}

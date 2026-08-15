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

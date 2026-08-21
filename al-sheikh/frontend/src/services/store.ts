import { api, ConsultationState, CaseContext, Question, Recommendation, HumanReview } from "./api";

// Pure TypeScript store interface compatible with Zustand structure
export interface ConsultationStoreState {
  consultationId: number | null;
  caseContext: CaseContext | null;
  answers: Record<string, any>;
  currentQuestion: Question | null;
  safetyStatus: string;
  inferenceStatus: string;
  recommendation: Recommendation | null;
  humanReview: HumanReview | null;
  conflicts: any[];
  explanationTrace: any | null;
  knowledgeVersion: string;
  loading: boolean;
  error: string | null;

  // Actions
  startNewConsultation: (payload: CaseContext) => Promise<void>;
  submitAnswer: (questionKey: string, value: any) => Promise<void>;
  loadConsultation: (id: number) => Promise<void>;
  recoverSession: () => boolean;
  clearSession: () => void;
}

// Memory-based or localStorage-backed premium store implementation
class CustomConsultationStore {
  private state: ConsultationStoreState;
  private listeners: Set<(state: ConsultationStoreState) => void> = new Set();

  constructor() {
    this.state = {
      consultationId: null,
      caseContext: null,
      answers: {},
      currentQuestion: null,
      safetyStatus: "SAFE",
      inferenceStatus: "SUCCESS",
      recommendation: null,
      humanReview: null,
      conflicts: [],
      explanationTrace: null,
      knowledgeVersion: "1.0.0",
      loading: false,
      error: null,

      startNewConsultation: this.startNewConsultation.bind(this),
      submitAnswer: this.submitAnswer.bind(this),
      loadConsultation: this.loadConsultation.bind(this),
      recoverSession: this.recoverSession.bind(this),
      clearSession: this.clearSession.bind(this),
    };
  }

  getState(): ConsultationStoreState {
    return this.state;
  }

  subscribe(listener: (state: ConsultationStoreState) => void) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private updateState(partialState: Partial<ConsultationStoreState>) {
    this.state = { ...this.state, ...partialState };
    this.listeners.forEach((listener) => listener(this.state));
  }

  private saveToLocalStorage(id: number) {
    try {
      localStorage.setItem("al_sheikh_active_consultation_id", id.toString());
    } catch (e) {
      console.warn("Storage not available:", e);
    }
  }

  async startNewConsultation(payload: CaseContext) {
    this.updateState({ loading: true, error: null });
    try {
      const res = await api.startConsultation(payload);
      this.updateState({
        consultationId: res.id,
        caseContext: res.case_context,
        answers: res.answers,
        currentQuestion: res.current_question,
        safetyStatus: res.safety_status,
        inferenceStatus: res.inference_status,
        recommendation: res.recommendation,
        humanReview: res.human_review,
        conflicts: res.conflicts,
        explanationTrace: res.explanation_trace,
        knowledgeVersion: res.knowledge_version,
        loading: false,
      });
      this.saveToLocalStorage(res.id);
    } catch (err: any) {
      this.updateState({ error: err.message || "Failed to start consultation", loading: false });
      throw err;
    }
  }

  async submitAnswer(questionKey: string, value: any) {
    const id = this.state.consultationId;
    if (!id) {
      this.updateState({ error: "No active consultation session found" });
      return;
    }

    this.updateState({ loading: true, error: null });
    try {
      const res = await api.submitAnswer(id, questionKey, value);
      this.updateState({
        consultationId: res.id,
        caseContext: res.case_context,
        answers: res.answers,
        currentQuestion: res.current_question,
        safetyStatus: res.safety_status,
        inferenceStatus: res.inference_status,
        recommendation: res.recommendation,
        humanReview: res.human_review,
        conflicts: res.conflicts,
        explanationTrace: res.explanation_trace,
        knowledgeVersion: res.knowledge_version,
        loading: false,
      });
    } catch (err: any) {
      this.updateState({ error: err.message || "Failed to submit answer", loading: false });
      throw err;
    }
  }

  async loadConsultation(id: number) {
    this.updateState({ loading: true, error: null });
    try {
      const res = await api.getConsultation(id);
      this.updateState({
        consultationId: res.id,
        caseContext: res.case_context,
        answers: res.answers,
        currentQuestion: res.current_question,
        safetyStatus: res.safety_status,
        inferenceStatus: res.inference_status,
        recommendation: res.recommendation,
        humanReview: res.human_review,
        conflicts: res.conflicts,
        explanationTrace: res.explanation_trace,
        knowledgeVersion: res.knowledge_version,
        loading: false,
      });
      this.saveToLocalStorage(res.id);
    } catch (err: any) {
      this.updateState({ error: err.message || "Failed to load consultation", loading: false });
      throw err;
    }
  }

  recoverSession(): boolean {
    try {
      const storedId = localStorage.getItem("al_sheikh_active_consultation_id");
      if (storedId) {
        const id = parseInt(storedId, 10);
        if (!isNaN(id)) {
          this.loadConsultation(id);
          return true;
        }
      }
    } catch (e) {
      console.warn("Storage not available:", e);
    }
    return false;
  }

  clearSession() {
    try {
      localStorage.removeItem("al_sheikh_active_consultation_id");
    } catch (e) {
      console.warn("Storage not available:", e);
    }
    this.updateState({
      consultationId: null,
      caseContext: null,
      answers: {},
      currentQuestion: null,
      safetyStatus: "SAFE",
      inferenceStatus: "SUCCESS",
      recommendation: null,
      humanReview: null,
      conflicts: [],
      explanationTrace: null,
      knowledgeVersion: "1.0.0",
      loading: false,
      error: null,
    });
  }
}

// Export a singleton instance of the consultation store
export const consultationStore = new CustomConsultationStore();

export type CEFRLevel = "A1" | "A2" | "B1" | "B2" | "C1" | "C2";

export interface RetrievedDoc {
  text: string;
  source: string;
  source_id: string;
  score: number;
}

export interface QuizItem {
  question: string;
  choices: string[];
  answer_index: number;
  explanation: string;
  source_doc_ids: string[];
}

export interface GradedItem {
  question: string;
  user_answer_index: number;
  correct_answer_index: number;
  is_correct: boolean;
  explanation: string;
}

export interface QuizResults {
  score: number;
  total: number;
  percentage: number;
  items: GradedItem[];
}

export type LanguageCode = "es" | "fr";

export const LANGUAGES: { code: LanguageCode; name: string; flag: string }[] = [
  { code: "es", name: "Spanish", flag: "🇪🇸" },
  { code: "fr", name: "French", flag: "🇫🇷" },
];

export interface TurnResponse {
  user_id: string;
  target_language: LanguageCode;
  cefr_level: CEFRLevel;
  current_topic: string | null;
  lesson_content: string | null;
  retrieved_docs: RetrievedDoc[];
  quiz: QuizItem[] | null;
  quiz_results: QuizResults | null;
}

export interface AttemptDTO {
  topic: string;
  score: number;
  total: number;
  created_at: string;
}

export interface ProgressDTO {
  cefr_level: CEFRLevel;
  topics_seen: number;
  topics_due: number;
  recent_attempts: AttemptDTO[];
}

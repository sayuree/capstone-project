import { useState } from "react";
import type { QuizItem, QuizResults } from "../lib/types";

interface Props {
  quiz: QuizItem[];
  results: QuizResults | null;
  onSubmit: (answers: number[]) => void;
  onNext: () => void;
  submitting: boolean;
  advancing: boolean;
}

export function QuizCard({ quiz, results, onSubmit, onNext, submitting, advancing }: Props) {
  const [answers, setAnswers] = useState<(number | null)[]>(
    () => Array(quiz.length).fill(null)
  );

  if (results) {
    return <GradedQuiz quiz={quiz} results={results} onNext={onNext} advancing={advancing} />;
  }

  const allAnswered = answers.every((a) => a !== null);

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-6 md:p-8">
      <h3 className="text-lg font-semibold mb-4 text-slate-900">Quick check</h3>
      <ol className="space-y-5">
        {quiz.map((q, qi) => (
          <li key={qi} className="space-y-2">
            <div className="flex gap-2">
              <span className="text-xs text-slate-400 mt-1 shrink-0">{qi + 1}.</span>
              <p className="text-sm text-slate-800 font-medium">{q.question}</p>
            </div>
            <div className="ml-6 space-y-1.5">
              {q.choices.map((choice, ci) => (
                <label
                  key={ci}
                  className={`flex items-center gap-2 text-sm px-3 py-2 rounded-lg cursor-pointer transition border ${
                    answers[qi] === ci
                      ? "bg-orange-50 border-orange-200 text-orange-900"
                      : "border-transparent hover:bg-slate-50"
                  }`}
                >
                  <input
                    type="radio"
                    name={`q-${qi}`}
                    checked={answers[qi] === ci}
                    onChange={() => {
                      const next = [...answers];
                      next[qi] = ci;
                      setAnswers(next);
                    }}
                    className="accent-orange-600"
                  />
                  <span>{choice}</span>
                </label>
              ))}
            </div>
          </li>
        ))}
      </ol>
      <button
        type="button"
        disabled={!allAnswered || submitting}
        onClick={() => onSubmit(answers as number[])}
        className="mt-6 px-4 py-2 rounded-lg bg-orange-600 text-white text-sm font-medium hover:bg-orange-700 disabled:bg-slate-300 disabled:cursor-not-allowed transition"
      >
        {submitting ? "Grading…" : "Submit answers"}
      </button>
    </div>
  );
}

function GradedQuiz({
  quiz,
  results,
  onNext,
  advancing,
}: {
  quiz: QuizItem[];
  results: QuizResults;
  onNext: () => void;
  advancing: boolean;
}) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-6 md:p-8">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-slate-900">Results</h3>
        <span
          className={`text-sm font-semibold ${
            results.percentage >= 0.8
              ? "text-emerald-700"
              : results.percentage >= 0.6
              ? "text-amber-700"
              : "text-rose-700"
          }`}
        >
          {results.score} / {results.total}
        </span>
      </div>
      <ol className="space-y-4">
        {results.items.map((item, i) => (
          <li
            key={i}
            className={`rounded-lg border p-3 ${
              item.is_correct
                ? "border-emerald-200 bg-emerald-50"
                : "border-rose-200 bg-rose-50"
            }`}
          >
            <div className="flex items-start gap-2">
              <span className="text-sm" aria-hidden>
                {item.is_correct ? "✓" : "✗"}
              </span>
              <div className="flex-1">
                <p className="text-sm font-medium text-slate-800">{item.question}</p>
                <p className="text-xs text-slate-600 mt-1">
                  Your answer:{" "}
                  <span className={item.is_correct ? "text-emerald-700" : "text-rose-700"}>
                    {quiz[i].choices[item.user_answer_index]}
                  </span>
                  {!item.is_correct && (
                    <>
                      {" · "}
                      Correct:{" "}
                      <span className="text-emerald-700">
                        {quiz[i].choices[item.correct_answer_index]}
                      </span>
                    </>
                  )}
                </p>
                <p className="text-xs text-slate-500 mt-1.5 italic">{item.explanation}</p>
              </div>
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-6 flex justify-end">
        <button
          type="button"
          onClick={onNext}
          disabled={advancing}
          className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:bg-slate-400 disabled:cursor-not-allowed transition inline-flex items-center gap-1.5"
        >
          {advancing ? "Loading next lesson…" : (<>Next topic <span aria-hidden>→</span></>)}
        </button>
      </div>
    </div>
  );
}

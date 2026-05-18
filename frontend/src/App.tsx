import { useCallback, useEffect, useRef, useState } from "react";

import { AgentStepIndicator } from "./components/AgentStepIndicator";
import { LanguagePicker } from "./components/LanguagePicker";
import { LessonView } from "./components/LessonView";
import { LevelBadge } from "./components/LevelBadge";
import { ProgressSidebar } from "./components/ProgressSidebar";
import { QuizCard } from "./components/QuizCard";
import { getProgress, resetSession, streamTurn } from "./lib/api";
import type { LanguageCode, ProgressDTO, TurnResponse } from "./lib/types";

const USER_ID_BY_LANG: Record<LanguageCode, string> = {
  es: "demo-es",
  fr: "demo-fr",
};

export default function App() {
  const [language, setLanguage] = useState<LanguageCode>("es");
  const [turn, setTurn] = useState<TurnResponse | null>(null);
  const [progress, setProgress] = useState<ProgressDTO | null>(null);
  const [activeAgent, setActiveAgent] = useState<string | null>(null);
  const [completedAgents, setCompletedAgents] = useState<Set<string>>(new Set());
  const [toolCalls, setToolCalls] = useState<string[]>([]);
  const [streamingLesson, setStreamingLesson] = useState<string>("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const initRan = useRef(false);

  const userId = USER_ID_BY_LANG[language];

  const refreshProgress = useCallback(async (lang: LanguageCode) => {
    try {
      setProgress(await getProgress(USER_ID_BY_LANG[lang]));
    } catch (e) {
      console.warn(e);
    }
  }, []);

  const runTurn = useCallback(
    async (lang: LanguageCode, quizAnswers?: number[]) => {
      setError(null);
      setStreaming(true);
      setActiveAgent(null);
      setCompletedAgents(new Set());
      setToolCalls([]);
      setStreamingLesson("");

      try {
        for await (const event of streamTurn(USER_ID_BY_LANG[lang], lang, quizAnswers)) {
          switch (event.type) {
            case "agent_start":
              setActiveAgent(event.agent);
              if (event.agent === "content") setStreamingLesson("");
              break;
            case "agent_end":
              setCompletedAgents((prev) => new Set(prev).add(event.agent));
              setActiveAgent(null);
              break;
            case "token":
              setStreamingLesson((prev) => prev + event.delta);
              break;
            case "tool_start":
              setToolCalls((prev) => [...prev, event.tool]);
              break;
            case "final":
              setTurn(event.state);
              break;
            case "error":
              setError(event.message);
              break;
          }
        }
        await refreshProgress(lang);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setStreaming(false);
        setActiveAgent(null);
      }
    },
    [refreshProgress]
  );

  useEffect(() => {
    if (initRan.current) return;
    initRan.current = true;
    runTurn(language);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleLanguageChange = async (next: LanguageCode) => {
    if (next === language || streaming) return;
    setLanguage(next);
    setTurn(null);
    setProgress(null);
    await runTurn(next);
  };

  const handleNext = async () => {
    await resetSession(userId);
    await runTurn(language);
  };

  const handleReset = async () => {
    if (!confirm("Reset your session? This clears the current lesson but keeps your level.")) return;
    await resetSession(userId);
    await runTurn(language);
  };

  const showStepper = streaming || activeAgent !== null;
  const displayedLesson = streaming && streamingLesson
    ? streamingLesson
    : turn?.lesson_content ?? null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <h1 className="text-lg font-semibold text-slate-900 truncate">
              Language Learning Companion
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <LanguagePicker value={language} onChange={handleLanguageChange} disabled={streaming} />
            {turn && <LevelBadge level={turn.cefr_level} />}
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-8 grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {error && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-lg p-4 text-sm">
              <strong className="font-semibold">Error:</strong> {error}
              <button
                onClick={() => runTurn(language)}
                className="ml-3 underline hover:no-underline"
              >
                Retry
              </button>
            </div>
          )}

          {showStepper && (
            <AgentStepIndicator
              activeAgent={activeAgent}
              completedAgents={completedAgents}
              toolCalls={toolCalls}
            />
          )}

          <LessonView
            topic={turn?.current_topic ?? null}
            lesson={displayedLesson}
            docs={turn?.retrieved_docs ?? []}
          />

          {!streaming && turn?.quiz && turn.quiz.length > 0 && (
            <QuizCard
              quiz={turn.quiz}
              results={turn.quiz_results}
              submitting={false}
              onSubmit={(answers) => runTurn(language, answers)}
            />
          )}
        </div>

        <ProgressSidebar
          progress={progress}
          currentTopic={turn?.current_topic ?? null}
          onNext={handleNext}
          onReset={handleReset}
        />
      </main>
    </div>
  );
}

import { useCallback, useState } from "react";

import { AgentStepIndicator } from "./components/AgentStepIndicator";
import { LanguagePicker } from "./components/LanguagePicker";
import { LessonView } from "./components/LessonView";
import { LevelBadge } from "./components/LevelBadge";
import { ProgressSidebar } from "./components/ProgressSidebar";
import { QuizCard } from "./components/QuizCard";
import { getProgress, resetSession, streamNext, streamTurn } from "./lib/api";
import type { StreamEvent } from "./lib/api";
import type { LanguageCode, ProgressDTO, TurnResponse } from "./lib/types";

const USER_ID_BY_LANG: Record<LanguageCode, string> = {
  es: "demo-es",
  fr: "demo-fr",
};

type StreamSource = (lang: LanguageCode) => AsyncGenerator<StreamEvent>;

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
  const [hasStarted, setHasStarted] = useState(false);

  const userId = USER_ID_BY_LANG[language];

  const refreshProgress = useCallback(async (lang: LanguageCode) => {
    try {
      setProgress(await getProgress(USER_ID_BY_LANG[lang]));
    } catch (e) {
      console.warn(e);
    }
  }, []);

  const consumeStream = useCallback(
    async (lang: LanguageCode, source: StreamSource) => {
      setError(null);
      setStreaming(true);
      setActiveAgent(null);
      setCompletedAgents(new Set());
      setToolCalls([]);
      setStreamingLesson("");

      try {
        for await (const event of source(lang)) {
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

  const runTurn = useCallback(
    (lang: LanguageCode, quizAnswers?: number[]) =>
      consumeStream(lang, (l) => streamTurn(USER_ID_BY_LANG[l], l, quizAnswers)),
    [consumeStream]
  );

  const advance = useCallback(
    (lang: LanguageCode) =>
      consumeStream(lang, (l) => streamNext(USER_ID_BY_LANG[l], l)),
    [consumeStream]
  );

  const handleStart = async () => {
    setHasStarted(true);
    await runTurn(language);
  };

  const handleLanguageChange = async (next: LanguageCode) => {
    if (next === language || streaming) return;
    setLanguage(next);
    setTurn(null);
    setProgress(null);
    if (hasStarted) {
      await runTurn(next);
    }
  };

  const handleNext = () => advance(language);

  const handleReset = async () => {
    if (!confirm("Reset your session? This clears the current lesson but keeps your level.")) return;
    await resetSession(userId);
    setTurn(null);
    setHasStarted(false);
  };

  const showStepper = streaming || activeAgent !== null;
  const displayedLesson = streaming && streamingLesson
    ? streamingLesson
    : turn?.lesson_content ?? null;
  const isGraded = Boolean(turn?.quiz_results);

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
                onClick={() => (hasStarted ? runTurn(language) : handleStart())}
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

          {!hasStarted && !streaming ? (
            <LandingCard
              language={language}
              onStart={handleStart}
            />
          ) : (
            <>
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
                  advancing={streaming}
                  onSubmit={(answers) => runTurn(language, answers)}
                  onNext={handleNext}
                />
              )}
            </>
          )}
        </div>

        <ProgressSidebar
          progress={progress}
          currentTopic={turn?.current_topic ?? null}
          onNext={handleNext}
          onReset={handleReset}
          nextLabel={isGraded ? "Next topic" : "Skip topic"}
          disabled={streaming || !hasStarted}
        />
      </main>
    </div>
  );
}

function LandingCard({
  language,
  onStart,
}: {
  language: LanguageCode;
  onStart: () => void;
}) {
  const langName = language === "es" ? "Spanish" : "French";
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-8 md:p-12 text-center">
      <h2 className="text-xl font-semibold text-slate-900 mb-2">
        Ready for your {langName} lesson?
      </h2>
      <p className="text-sm text-slate-600 max-w-md mx-auto mb-6">
        We&apos;ll pick a CEFR-appropriate topic, write a grounded lesson, and
        finish with a short quiz. Switch languages at the top right.
      </p>
      <button
        type="button"
        onClick={onStart}
        className="px-5 py-2.5 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 transition"
      >
        Start lesson
      </button>
    </div>
  );
}

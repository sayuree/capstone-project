import type { ProgressDTO } from "../lib/types";
import { LevelBadge } from "./LevelBadge";

interface Props {
  progress: ProgressDTO | null;
  currentTopic: string | null;
  onNext: () => void;
  onReset: () => void;
  nextLabel?: string;
  disabled?: boolean;
}

export function ProgressSidebar({
  progress,
  currentTopic,
  onNext,
  onReset,
  nextLabel = "Next lesson",
  disabled = false,
}: Props) {
  return (
    <aside className="bg-white rounded-xl border border-slate-200 p-6 space-y-5">
      <div>
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Your level</h3>
        {progress ? (
          <div className="flex items-center gap-2">
            <LevelBadge level={progress.cefr_level} />
            <span className="text-xs text-slate-500">
              {progress.topics_seen} topic{progress.topics_seen === 1 ? "" : "s"} seen
            </span>
          </div>
        ) : (
          <div className="h-6 w-16 bg-slate-100 rounded animate-pulse" />
        )}
      </div>

      <div>
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Current topic</h3>
        <p className="text-sm text-slate-600 break-words">
          {currentTopic ?? <span className="text-slate-400">—</span>}
        </p>
      </div>

      {progress && progress.recent_attempts.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-700 mb-2">Recent attempts</h3>
          <ul className="space-y-1.5">
            {progress.recent_attempts.slice(0, 5).map((a, i) => (
              <li key={i} className="flex justify-between gap-2 text-xs">
                <span className="text-slate-600 truncate" title={a.topic}>
                  {a.topic}
                </span>
                <span
                  className={
                    a.total > 0 && a.score / a.total >= 0.6
                      ? "text-emerald-700 font-medium"
                      : "text-rose-700 font-medium"
                  }
                >
                  {Math.round(a.score)}/{Math.round(a.total)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="pt-4 border-t border-slate-100 space-y-2">
        <button
          type="button"
          onClick={onNext}
          disabled={disabled}
          className="w-full px-3 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:bg-slate-300 disabled:cursor-not-allowed transition"
        >
          {nextLabel}
        </button>
        <button
          type="button"
          onClick={onReset}
          disabled={disabled}
          className="w-full px-3 py-2 rounded-lg border border-slate-200 text-slate-600 text-xs hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed transition"
        >
          Reset session
        </button>
      </div>
    </aside>
  );
}

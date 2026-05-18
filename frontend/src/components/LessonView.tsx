import ReactMarkdown from "react-markdown";
import type { RetrievedDoc } from "../lib/types";

interface Props {
  topic: string | null;
  lesson: string | null;
  docs: RetrievedDoc[];
}

export function LessonView({ topic, lesson, docs }: Props) {
  if (!lesson) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-slate-500">
        <p className="text-sm">Loading your next lesson…</p>
      </div>
    );
  }

  return (
    <article className="bg-white rounded-xl border border-slate-200 p-6 md:p-8">
      {topic && (
        <div className="text-xs uppercase tracking-wide text-slate-500 mb-2">
          Topic · {topic}
        </div>
      )}
      <div className="prose prose-slate prose-headings:font-semibold prose-h2:mt-0 prose-h2:mb-3 max-w-none">
        <ReactMarkdown>{lesson}</ReactMarkdown>
      </div>
      {docs.length > 0 && (
        <details className="mt-6 group">
          <summary className="text-xs text-slate-500 cursor-pointer hover:text-slate-700 select-none">
            Sources ({docs.length}) — click to expand
          </summary>
          <ol className="mt-3 space-y-2 text-xs text-slate-600 list-decimal list-inside">
            {docs.map((d, i) => (
              <li key={d.source_id}>
                <span className="font-medium text-slate-800">[#{i + 1}] {d.source}</span>{" "}
                <span className="text-slate-500">— {d.text.slice(0, 120)}{d.text.length > 120 ? "…" : ""}</span>
              </li>
            ))}
          </ol>
        </details>
      )}
    </article>
  );
}

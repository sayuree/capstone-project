type Status = "pending" | "running" | "done";

const ORDER: { id: string; label: string }[] = [
  { id: "progress", label: "Picking topic" },
  { id: "content", label: "Writing lesson" },
  { id: "quiz", label: "Generating quiz" },
];

interface Props {
  activeAgent: string | null;
  completedAgents: Set<string>;
  toolCalls: string[];
}

export function AgentStepIndicator({ activeAgent, completedAgents, toolCalls }: Props) {
  const statusOf = (id: string): Status => {
    if (completedAgents.has(id)) return "done";
    if (activeAgent === id) return "running";
    return "pending";
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 flex items-center gap-3 flex-wrap">
      {ORDER.map((step, i) => {
        const status = statusOf(step.id);
        return (
          <div key={step.id} className="flex items-center gap-2 text-sm">
            <span
              className={`w-5 h-5 rounded-full inline-flex items-center justify-center text-xs ${
                status === "done"
                  ? "bg-emerald-100 text-emerald-700"
                  : status === "running"
                  ? "bg-orange-100 text-orange-700 animate-pulse"
                  : "bg-slate-100 text-slate-400"
              }`}
              aria-hidden
            >
              {status === "done" ? "✓" : status === "running" ? "◌" : i + 1}
            </span>
            <span
              className={
                status === "running"
                  ? "text-slate-900 font-medium"
                  : status === "done"
                  ? "text-slate-500"
                  : "text-slate-400"
              }
            >
              {step.label}
            </span>
            {i < ORDER.length - 1 && (
              <span className="text-slate-300 mx-1" aria-hidden>
                →
              </span>
            )}
          </div>
        );
      })}
      {toolCalls.length > 0 && (
        <span className="ml-auto text-xs text-slate-500 inline-flex items-center gap-1">
          <span className="inline-block w-1.5 h-1.5 bg-orange-500 rounded-full animate-pulse" />
          MCP: {toolCalls[toolCalls.length - 1]}
        </span>
      )}
    </div>
  );
}

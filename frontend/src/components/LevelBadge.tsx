import type { CEFRLevel } from "../lib/types";

const LEVEL_COLORS: Record<CEFRLevel, string> = {
  A1: "bg-emerald-100 text-emerald-800 ring-emerald-200",
  A2: "bg-lime-100 text-lime-800 ring-lime-200",
  B1: "bg-amber-100 text-amber-800 ring-amber-200",
  B2: "bg-orange-100 text-orange-800 ring-orange-200",
  C1: "bg-rose-100 text-rose-800 ring-rose-200",
  C2: "bg-purple-100 text-purple-800 ring-purple-200",
};

export function LevelBadge({ level }: { level: CEFRLevel }) {
  return (
    <span
      className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold ring-1 ring-inset ${LEVEL_COLORS[level]}`}
    >
      {level}
    </span>
  );
}

import type { LanguageCode } from "../lib/types";
import { LANGUAGES } from "../lib/types";

interface Props {
  value: LanguageCode;
  onChange: (lang: LanguageCode) => void;
  disabled?: boolean;
}

export function LanguagePicker({ value, onChange, disabled }: Props) {
  return (
    <div className="inline-flex rounded-lg bg-slate-100 p-1 text-sm">
      {LANGUAGES.map((lang) => (
        <button
          key={lang.code}
          type="button"
          disabled={disabled}
          onClick={() => onChange(lang.code)}
          className={`px-3 py-1 rounded-md transition flex items-center gap-1.5 ${
            value === lang.code
              ? "bg-white text-slate-900 shadow-sm"
              : "text-slate-500 hover:text-slate-700"
          } ${disabled ? "cursor-not-allowed opacity-50" : ""}`}
        >
          <span aria-hidden>{lang.flag}</span>
          <span>{lang.name}</span>
        </button>
      ))}
    </div>
  );
}

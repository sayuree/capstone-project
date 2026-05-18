"""Heuristic CEFR tagger for Spanish or French text.

Combines two signals:
- Sentence length (word count)
- Grammatical complexity markers (subjunctive endings, conditional, perfect tense)

Returns the more advanced of the two estimates, so a short but
grammatically complex sentence isn't mistagged as A1.

This is intentionally simple. Future work: weight by vocab frequency
against PCIC A1/A2 lists, or train a small classifier.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

CEFRLevel = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
LEVELS: list[CEFRLevel] = ["A1", "A2", "B1", "B2", "C1", "C2"]

# Word-tokenizing regex — accept Spanish + French diacritics so French text
# isn't undercounted.
_WORD_RE = re.compile(r"[a-zàâçèéêëîïôœùûüÿáíóúñ']+", re.IGNORECASE)


# ----- Spanish complexity markers --------------------------------------------

_ES_CONDITIONAL_RE = re.compile(r"\w+r[íi](?:a|as|amos|an|ais)\b", re.IGNORECASE)
_ES_PAST_SUBJ_RE = re.compile(
    r"\w+(?:ara|aras|áramos|aran|ase|ases|ásemos|asen|"
    r"iera|ieras|iéramos|ieran|iese|ieses|iésemos|iesen)\b",
    re.IGNORECASE,
)
_ES_PRESENT_SUBJ_RE = re.compile(
    r"\b(?:ojalá|aunque|para que|antes de que|a menos que|"
    r"sin que|con tal de que|en caso de que|cuando)\b",
    re.IGNORECASE,
)
_ES_PERFECT_RE = re.compile(
    r"\b(?:he|has|ha|hemos|han|había|habías|habíamos|habían|"
    r"haya|hayas|hayamos|hayan)\s+\w+(?:ado|ido|to|cho|so)\b",
    re.IGNORECASE,
)


# ----- French complexity markers ---------------------------------------------

# Conditional: stem + r + imparfait endings (parlerais, finirait, parlerions…).
# Some imparfait forms of -ir/-re verbs (courions, vendrions-style) overlap;
# they're also B1+ so the outcome is unchanged.
_FR_CONDITIONAL_RE = re.compile(
    r"\w+r(?:ais|ait|ions|iez|aient)\b",
    re.IGNORECASE,
)

# Imparfait du subjonctif + passé simple — both B2+. Distinctive circumflex
# endings (-ât/-ût/-ît) and triple-letter -ssions/-ssiez/-ssent forms.
_FR_PAST_SUBJ_RE = re.compile(
    r"\w+(?:ât|ût|ît|assions|assiez|assent|"
    r"ussions|ussiez|ussent|îmes|îtes|irent|urent)\b",
    re.IGNORECASE,
)

# Present subjunctive triggers — fixed conjunctions that force subjunctive.
_FR_PRESENT_SUBJ_RE = re.compile(
    r"\b(?:bien que|quoique|avant que|pour que|sans que|"
    r"à moins que|en attendant que|afin que|"
    r"à condition que|pourvu que|il faut que|jusqu'à ce que)\b",
    re.IGNORECASE,
)

# Passé composé / plus-que-parfait: avoir/être + past participle. Requires
# either a regular -é(e)(s) ending or a whitelisted irregular participle so
# we don't false-positive on "il a très faim" (très ending in s).
_FR_PERFECT_RE = re.compile(
    r"\b(?:a|ai|as|avons|avez|ont|"
    r"avais|avait|avions|aviez|avaient|"
    r"suis|es|est|sommes|sont|"
    r"étais|était|étions|étiez|étaient)\s+"
    r"(?:\w+(?:é|ée|és|ées)|"
    r"vu|vue|vus|vues|dit|dite|dits|dites|"
    r"fait|faite|faits|faites|mis|mise|mises|"
    r"pris|prise|prises|été|eu|eue|eus|eues|"
    r"allé|allée|allés|allées|venu|venue|venus|venues|"
    r"fini|finie|finis|finies|écrit|écrite|écrits|écrites)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _ComplexityPatterns:
    conditional: re.Pattern[str]
    past_subjunctive: re.Pattern[str]
    present_subjunctive: re.Pattern[str]
    perfect: re.Pattern[str]


_PATTERNS_BY_LANG: dict[str, _ComplexityPatterns] = {
    "es": _ComplexityPatterns(
        conditional=_ES_CONDITIONAL_RE,
        past_subjunctive=_ES_PAST_SUBJ_RE,
        present_subjunctive=_ES_PRESENT_SUBJ_RE,
        perfect=_ES_PERFECT_RE,
    ),
    "fr": _ComplexityPatterns(
        conditional=_FR_CONDITIONAL_RE,
        past_subjunctive=_FR_PAST_SUBJ_RE,
        present_subjunctive=_FR_PRESENT_SUBJ_RE,
        perfect=_FR_PERFECT_RE,
    ),
}


def _length_level(n_words: int) -> int:
    if n_words <= 5:
        return 0  # A1
    if n_words <= 9:
        return 1  # A2
    if n_words <= 15:
        return 2  # B1
    if n_words <= 22:
        return 3  # B2
    if n_words <= 32:
        return 4  # C1
    return 5  # C2


def _complexity_level(text: str, language: str) -> int:
    patterns = _PATTERNS_BY_LANG.get(language)
    if patterns is None:
        return 0
    if patterns.past_subjunctive.search(text) or patterns.conditional.search(text):
        return 2  # ≥ B1
    if patterns.perfect.search(text):
        return 1  # ≥ A2
    if patterns.present_subjunctive.search(text):
        return 2  # ≥ B1 (subjunctive triggers)
    return 0


def tag_cefr(text: str, language: str = "es") -> CEFRLevel:
    """Heuristic CEFR level for a sentence or passage.

    Args:
        text: The text to score.
        language: ISO 639-1 code. Supported: "es" (default), "fr". Unknown
            codes fall back to length-only scoring.
    """
    words = _WORD_RE.findall(text)
    if not words:
        return "A1"

    level_idx = max(_length_level(len(words)), _complexity_level(text, language))
    return LEVELS[min(level_idx, 5)]

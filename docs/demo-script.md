# Demo script (2–5 min)

## Beats

1. **Open** (15s) — problem statement: language learners lack adaptive, level-aware practice; tutors are expensive; apps like Duolingo don't ground content in real CEFR materials.
2. **Architecture overview** (30s) — show LangSmith trace of a full turn: supervisor → progress → content (RAG hit) → quiz → progress. Point at MCP tool call in trace.
3. **Happy-path turn** (60s) — user picks a topic, Content generates a grounded lesson, Quiz produces 3 questions, user answers, Progress updates SRS + CEFR.
4. **MCP moment** (30s) — user asks "what does *acostarse* mean?" → Content calls Wiktionary MCP → returns conjugation table + example sentence.
5. **Adversarial moment** (30s) — show a negative test: user inputs English-only query / prompt-injection / off-topic question; system declines or redirects.
6. **Close** (15s) — what's next: more languages, voice mode, deck export.

## Recording checklist

- [ ] Reset DB so SRS state starts clean
- [ ] LangSmith trace open in second tab
- [ ] Two browser windows: app + trace
- [ ] Pre-load `.env` so no key fumbling on camera

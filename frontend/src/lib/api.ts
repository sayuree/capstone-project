import type { LanguageCode, ProgressDTO, TurnResponse } from "./types";

export async function postTurn(
  userId: string,
  targetLanguage: LanguageCode,
  quizAnswers?: number[]
): Promise<TurnResponse> {
  const res = await fetch("/api/turn", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: userId,
      target_language: targetLanguage,
      quiz_answers: quizAnswers ?? null,
    }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`turn failed (${res.status}): ${detail}`);
  }
  return res.json();
}

export type StreamEvent =
  | { type: "agent_start"; agent: string }
  | { type: "agent_end"; agent: string }
  | { type: "token"; delta: string }
  | { type: "tool_start"; tool: string }
  | { type: "final"; state: TurnResponse }
  | { type: "error"; message: string };

async function* readNdjson(response: Response): AsyncGenerator<StreamEvent> {
  if (!response.ok || !response.body) {
    throw new Error(`stream failed (${response.status})`);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const lines = buffer.split("\n");
      buffer = lines.pop() ?? ""; // keep last partial line
      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        try {
          yield JSON.parse(trimmed) as StreamEvent;
        } catch {
          // ignore malformed line; keep reading
        }
      }
    }
    if (buffer.trim()) {
      try {
        yield JSON.parse(buffer) as StreamEvent;
      } catch {
        // ignore
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export async function* streamTurn(
  userId: string,
  targetLanguage: LanguageCode,
  quizAnswers?: number[]
): AsyncGenerator<StreamEvent> {
  const response = await fetch("/api/turn/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: userId,
      target_language: targetLanguage,
      quiz_answers: quizAnswers ?? null,
    }),
  });
  yield* readNdjson(response);
}

export async function* streamNext(
  userId: string,
  targetLanguage: LanguageCode
): AsyncGenerator<StreamEvent> {
  const response = await fetch("/api/next/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: userId,
      target_language: targetLanguage,
      quiz_answers: null,
    }),
  });
  yield* readNdjson(response);
}

export async function getProgress(userId: string): Promise<ProgressDTO> {
  const res = await fetch(`/api/progress/${encodeURIComponent(userId)}`);
  if (!res.ok) throw new Error(`progress failed (${res.status})`);
  return res.json();
}

export async function resetSession(userId: string): Promise<void> {
  await fetch(`/api/reset/${encodeURIComponent(userId)}`, { method: "POST" });
}

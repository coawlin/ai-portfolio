export type Mode = "auto" | "local" | "cloud";

export type Source = { n: number; title: string; source: string };

export type Meta = {
  provider: "local" | "cloud" | "mock";
  model: string;
  fallback_reason?: string;
  ttft_ms?: number;
  latency_ms?: number;
  input_tokens?: number;
  output_tokens?: number;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  meta?: Meta;
  error?: string;
  streaming?: boolean;
  /** The visitor pressed Stop: content is partial. */
  stopped?: boolean;
};

type Turn = Pick<ChatMessage, "role" | "content">;

// Keep these at or below the limits in api/app/main.py, or long conversations get rejected.
const HISTORY_MESSAGES = 12;
const HISTORY_CHARS = 4000;

/**
 * The part of the conversation worth sending as context for the next question.
 * Failed turns, and replies stopped before the first token, stay on screen but are left out.
 */
export function toHistory(messages: ChatMessage[]): Turn[] {
  return messages
    .filter((m) => m.content && !m.error)
    .slice(-HISTORY_MESSAGES)
    .map(({ role, content }) => ({ role, content: content.slice(0, HISTORY_CHARS) }));
}

type Handlers = {
  onSources: (s: Source[]) => void;
  onMeta: (m: Meta) => void;
  onToken: (t: string) => void;
  onDone: (m: Meta) => void;
  onError: (msg: string) => void;
};

/**
 * POST the conversation to /api/chat and parse the server-sent event stream.
 *
 * Event protocol (shared by the mock route and the FastAPI backend):
 *   sources → [{ n, title, source }]   retrieved context, sent first
 *   meta    → { provider, model }      which model is answering
 *   token   → { t }                    a text delta
 *   done    → { ttft_ms, latency_ms, … }
 *   error   → { message }
 *
 * EventSource only supports GET, so we read the fetch body stream by hand.
 */
export async function streamChat(
  messages: Turn[],
  mode: Mode,
  h: Handlers,
  signal: AbortSignal,
) {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages, mode }),
    signal,
  });
  if (!res.ok || !res.body) {
    let message = `Request failed (${res.status})`;
    try {
      // FastAPI sends a string for its own errors, but a list of objects for validation errors (422).
      const { detail } = await res.json();
      if (typeof detail === "string") message = detail;
    } catch {}
    h.onError(message);
    return;
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += value;
    // Events are separated by a blank line; a network chunk may end mid-event, so keep the remainder buffered.
    let idx;
    while ((idx = buf.indexOf("\n\n")) !== -1) {
      const raw = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      const event = raw.match(/^event: (.+)$/m)?.[1];
      const data = raw.match(/^data: (.+)$/m)?.[1];
      if (!event || !data) continue;
      const payload = JSON.parse(data);
      if (event === "sources") h.onSources(payload);
      else if (event === "meta") h.onMeta(payload);
      else if (event === "token") h.onToken(payload.t);
      else if (event === "done") h.onDone(payload);
      else if (event === "error") h.onError(payload.message);
    }
  }
}

export const uid = () => Math.random().toString(36).slice(2, 10);

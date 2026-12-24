/**
 * Mock chat endpoint for frontend development.
 *
 * It speaks the same SSE protocol as the FastAPI backend (see lib/chat.ts), so the UI can be built,
 * tested and demoed before the backend exists. When API_URL is set, next.config.ts rewrites /api/*
 * to the real backend before this route is reached.
 */
const ANSWERS: { match: RegExp; sources: [string, string][]; text: string }[] = [
  {
    match: /\b(llms?|ai|agents?|agentic|production)\b/i,
    sources: [
      ["Work Experience › Apple", "experience.md"],
      ["Skills › AI and LLM engineering", "skills.md"],
    ],
    text:
      "At **Apple**, Coaw integrated an **agentic LLM assistant** with human-in-the-loop validation [1]:\n\n" +
      "- It maps unstructured text directly to structured database records\n" +
      "- A person reviews each proposed record, which removed manual transcription [1]\n\n" +
      "He's also building this site: hybrid RAG with local inference and cloud fallback [2].",
  },
  {
    match: /contact|email|reach|touch|hire/i,
    sources: [["About › Contact", "about.md"]],
    text: "The best way to reach Coaw is by email at **coawlin@gmail.com**, or on [LinkedIn](https://www.linkedin.com/in/coawlin/) [1].",
  },
];

const FALLBACK = {
  sources: [["About Coaw Lin › Summary", "about.md"]] as [string, string][],
  text:
    "I'm running in **mock mode**, so this is a canned answer. Coaw is a Lead Software Engineer at JPMorgan Chase " +
    "with 7+ years of experience across real-time systems, data-heavy UIs and LLM features [1]. " +
    "Try asking about his AI experience or how to contact him.",
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function POST(req: Request) {
  const { messages } = (await req.json()) as { messages: { role: string; content: string }[] };
  const question = [...messages].reverse().find((m) => m.role === "user")?.content ?? "";
  const answer = ANSWERS.find((a) => a.match.test(question)) ?? FALLBACK;

  const enc = new TextEncoder();
  const sse = (event: string, data: unknown) => enc.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);

  const stream = new ReadableStream({
    async start(controller) {
      const t0 = Date.now();
      try {
        controller.enqueue(sse("sources", answer.sources.map(([title, source], i) => ({ n: i + 1, title, source }))));
        await sleep(400); // simulated retrieval + time to first token
        controller.enqueue(sse("meta", { provider: "mock", model: "mock-stream" }));
        const ttft = Date.now() - t0;
        const words = answer.text.split(/(?<=\s)/);
        for (const w of words) {
          if (req.signal.aborted) return;
          controller.enqueue(sse("token", { t: w }));
          await sleep(25);
        }
        controller.enqueue(
          sse("done", { provider: "mock", model: "mock-stream", ttft_ms: ttft, latency_ms: Date.now() - t0, output_tokens: words.length }),
        );
        controller.close();
      } catch {
        // The visitor pressed Stop or left: the stream is already closed, so there's nothing left to send.
      }
    },
  });

  return new Response(stream, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", "X-Accel-Buffering": "no" },
  });
}

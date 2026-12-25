import { SUGGESTIONS } from "@/lib/profile";

export function Welcome({ onPick }: { onPick: (prompt: string) => void }) {
  return (
    <div className="mx-auto flex min-h-full max-w-3xl flex-col items-center justify-center px-4 py-10 text-center">
      <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">Hi, I&apos;m Coaw&apos;s AI.</h1>
      <p className="mt-3 max-w-xl text-mute">
        Ask me anything about his work as an engineer building AI products, from agentic LLM systems to real-time UIs.
        This site runs on a mini PC in his home lab.
      </p>
      <div className="mt-8 grid w-full grid-cols-1 gap-3 sm:grid-cols-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.title}
            onClick={() => onPick(s.prompt)}
            className="rounded-2xl border border-line p-4 text-left transition hover:bg-elev"
          >
            <div className="text-sm font-medium">{s.title}</div>
            <div className="mt-1 text-sm text-mute">{s.prompt}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

import { PROFILE, SIDEBAR_TOPICS } from "@/lib/profile";

export function Sidebar({ onAsk, onNewChat }: { onAsk: (prompt: string) => void; onNewChat: () => void }) {
  return (
    <aside className="hidden h-full w-72 shrink-0 flex-col border-r border-line bg-panel p-3 md:flex">
      <button
        onClick={onNewChat}
        className="mb-4 flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm hover:bg-elev"
      >
        <span className="text-lg leading-none">+</span> New chat
      </button>

      <div className="mb-5 flex items-center gap-3 px-1">
        <div className="grid h-10 w-10 place-items-center rounded-full bg-accent/15 font-semibold text-accent">CL</div>
        <div className="min-w-0">
          <div className="truncate font-medium">{PROFILE.name}</div>
          <div className="truncate text-xs text-mute">{PROFILE.title}</div>
        </div>
      </div>

      <SectionLabel>Ask about</SectionLabel>
      <nav className="mb-5 flex flex-col">
        {SIDEBAR_TOPICS.map((t) => (
          <button
            key={t.label}
            onClick={() => onAsk(t.prompt)}
            className="rounded-lg px-2 py-1.5 text-left text-sm hover:bg-elev"
          >
            {t.label}
          </button>
        ))}
      </nav>

      <SectionLabel>Links</SectionLabel>
      <nav className="flex flex-col">
        {PROFILE.links.map((l) => (
          <a
            key={l.label}
            href={l.href}
            target={l.href.startsWith("http") ? "_blank" : undefined}
            rel="noreferrer"
            className="rounded-lg px-2 py-1.5 text-sm hover:bg-elev"
          >
            {l.label} <span className="text-mute">↗</span>
          </a>
        ))}
      </nav>

      <div className="mt-auto rounded-xl border border-line bg-bg/60 p-3 text-xs leading-relaxed text-mute">
        <div className="mb-1 font-medium text-ink">Under the hood</div>
        FastAPI · hybrid RAG · Ollama → Claude fallback · k3s on a mini PC at home.
      </div>
    </aside>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return <div className="mb-1 px-2 text-xs font-medium uppercase tracking-wider text-mute">{children}</div>;
}

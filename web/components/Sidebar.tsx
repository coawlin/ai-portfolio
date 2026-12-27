"use client";

import type { Health } from "@/lib/health";
import { PROFILE, SIDEBAR_TOPICS } from "@/lib/profile";

export function Sidebar({
  open,
  health,
  onClose,
  onAsk,
  onNewChat,
}: {
  open: boolean;
  health: Health | null;
  onClose: () => void;
  onAsk: (prompt: string) => void;
  onNewChat: () => void;
}) {
  return (
    <>
      {/* Mobile: the sidebar is a drawer over a dimmed backdrop. Desktop: always visible. */}
      {open && <div className="fixed inset-0 z-20 bg-black/50 md:hidden" onClick={onClose} aria-hidden />}
      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-72 shrink-0 flex-col border-r border-line bg-panel p-3 transition-transform md:static md:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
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
            <div className="truncate text-xs text-mute">{PROFILE.sidebarTitle}</div>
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

        <div className="mt-auto rounded-xl border border-line bg-bg/60 p-3 text-xs text-mute">
          <div className="mb-2 font-medium text-ink">Under the hood</div>
          {health?.mock ? (
            <Status label="Mock API (no backend)" state="warn" />
          ) : (
            <>
              {health?.models?.includes("local") && (
                <Status label="Local LLM (SER9)" state={toState(health.local_available)} />
              )}
              <Status label="Vector search" state={toState(health?.embeddings)} />
              <Status label="API" state={toState(health?.ok)} />
            </>
          )}
        </div>
      </aside>
    </>
  );
}

type State = "ok" | "warn" | "unknown";
const toState = (v?: boolean): State => (v ? "ok" : v === false ? "warn" : "unknown");

function Status({ label, state }: { label: string; state: State }) {
  const dot = { ok: "bg-accent", warn: "bg-amber-400", unknown: "bg-line" }[state];
  return (
    <div className="flex items-center justify-between py-0.5">
      <span>{label}</span>
      <span className={`h-2 w-2 rounded-full ${dot}`} />
    </div>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return <div className="mb-1 px-2 text-xs font-medium uppercase tracking-wider text-mute">{children}</div>;
}

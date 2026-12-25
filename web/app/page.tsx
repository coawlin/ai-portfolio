"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Composer } from "@/components/Composer";
import { Message } from "@/components/Message";
import { Sidebar } from "@/components/Sidebar";
import { Welcome } from "@/components/Welcome";
import { streamChat, toHistory, uid, type ChatMessage, type Mode } from "@/lib/chat";
import { useHealth } from "@/lib/health";
import { PROFILE } from "@/lib/profile";

const MODES: { value: Mode; label: string; hint: string }[] = [
  { value: "auto", label: "Auto", hint: "Local model first, cloud fallback" },
  { value: "local", label: "Local · SER9", hint: "Open-weight model on a mini PC" },
  { value: "cloud", label: "Cloud · OpenAI", hint: "OpenAI API" },
];

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<Mode>("auto");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const health = useHealth();
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  // Update one message by id; streaming tokens arrive faster than renders, so always use the functional form.
  const patch = (id: string, fn: (m: ChatMessage) => Partial<ChatMessage>) =>
    setMessages((ms) => ms.map((m) => (m.id === id ? { ...m, ...fn(m) } : m)));

  const send = useCallback(
    async (text: string) => {
      if (busy) return;
      setDraft("");
      setSidebarOpen(false);
      const user: ChatMessage = { id: uid(), role: "user", content: text };
      const bot: ChatMessage = { id: uid(), role: "assistant", content: "", streaming: true };
      const history = toHistory([...messages, user]);
      setMessages((ms) => [...ms, user, bot]);
      setBusy(true);

      const ac = new AbortController();
      abortRef.current = ac;
      try {
        await streamChat(
          history,
          mode,
          {
            onSources: (sources) => patch(bot.id, () => ({ sources })),
            onMeta: (meta) => patch(bot.id, () => ({ meta })),
            onToken: (t) => patch(bot.id, (m) => ({ content: m.content + t })),
            onDone: (meta) => patch(bot.id, (m) => ({ meta: { ...m.meta, ...meta } })),
            onError: (error) => patch(bot.id, () => ({ error })),
          },
          ac.signal,
        );
      } catch (e) {
        // Stopping keeps whatever was streamed so far; only real failures show an error.
        if ((e as Error).name === "AbortError") patch(bot.id, () => ({ stopped: true }));
        else patch(bot.id, () => ({ error: "Network error. Please try again." }));
      } finally {
        patch(bot.id, () => ({ streaming: false }));
        setBusy(false);
        abortRef.current = null;
      }
    },
    [busy, messages, mode],
  );

  const stop = () => abortRef.current?.abort();

  const newChat = () => {
    stop();
    setMessages([]);
    setDraft("");
    setSidebarOpen(false);
  };

  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar open={sidebarOpen} health={health} onClose={() => setSidebarOpen(false)} onAsk={send} onNewChat={newChat} />

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 px-4 py-3">
          <button
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
            className="rounded-lg px-2 py-1 text-xl text-mute hover:bg-elev md:hidden"
          >
            ☰
          </button>
          {/* A menu only helps when there's more than one model to pick from */}
          {(health?.models?.length ?? 0) > 1 ? (
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as Mode)}
              title={MODES.find((m) => m.value === mode)?.hint}
              aria-label="Model"
              className="min-w-0 rounded-lg bg-transparent px-2 py-1 text-base font-medium outline-none hover:bg-elev md:text-lg"
            >
              {MODES.map((m) => (
                <option key={m.value} value={m.value} className="bg-panel text-base">
                  coawlin.ai · {m.label}
                </option>
              ))}
            </select>
          ) : (
            <span className="px-2 py-1 text-base font-medium md:text-lg">coawlin.ai</span>
          )}
          <a
            href={`mailto:${PROFILE.email}`}
            className="ml-auto whitespace-nowrap rounded-full border border-line px-3 py-1 text-sm hover:bg-elev"
          >
            Hire me
          </a>
        </header>

        <div className="flex-1 overflow-y-auto">
          {messages.length === 0 ? (
            <Welcome onPick={send} />
          ) : (
            <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-6">
              {messages.map((m) => (
                <Message key={m.id} msg={m} />
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        <Composer value={draft} onChange={setDraft} onSend={send} onStop={stop} busy={busy} />
      </main>
    </div>
  );
}

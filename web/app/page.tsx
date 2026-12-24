"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Composer } from "@/components/Composer";
import { Message } from "@/components/Message";
import { Sidebar } from "@/components/Sidebar";
import { Welcome } from "@/components/Welcome";
import { streamChat, uid, type ChatMessage } from "@/lib/chat";
import { PROFILE } from "@/lib/profile";

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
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
      const user: ChatMessage = { id: uid(), role: "user", content: text };
      const bot: ChatMessage = { id: uid(), role: "assistant", content: "", streaming: true };
      // Failed turns are shown to the visitor but not sent back to the model as history.
      const history = [...messages.filter((m) => !m.error), user].map(({ role, content }) => ({ role, content }));
      setMessages((ms) => [...ms, user, bot]);
      setBusy(true);

      const ac = new AbortController();
      abortRef.current = ac;
      try {
        await streamChat(
          history,
          "auto",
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
        if ((e as Error).name !== "AbortError") patch(bot.id, () => ({ error: "Network error. Please try again." }));
      } finally {
        patch(bot.id, () => ({ streaming: false }));
        setBusy(false);
        abortRef.current = null;
      }
    },
    [busy, messages],
  );

  const newChat = () => {
    abortRef.current?.abort();
    setMessages([]);
    setDraft("");
  };

  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar onAsk={send} onNewChat={newChat} />

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 px-4 py-3">
          <span className="px-2 py-1 text-base font-medium md:text-lg">coawlin.ai</span>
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

        <Composer value={draft} onChange={setDraft} onSend={send} disabled={busy} />
      </main>
    </div>
  );
}

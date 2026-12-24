"use client";

import { useState } from "react";
import { Composer } from "@/components/Composer";
import { Sidebar } from "@/components/Sidebar";
import { Welcome } from "@/components/Welcome";
import { PROFILE } from "@/lib/profile";

export default function ChatPage() {
  const [draft, setDraft] = useState("");

  // Static shell: picking a suggestion fills the composer. Sending is wired up in the chat-flow commit.
  const send = (_text: string) => setDraft("");

  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar onAsk={setDraft} />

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
          <Welcome onPick={setDraft} />
        </div>

        <Composer value={draft} onChange={setDraft} onSend={send} />
      </main>
    </div>
  );
}

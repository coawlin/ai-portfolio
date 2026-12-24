"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "@/lib/chat";

/** Turn "[2]" citations into markdown links that render as small chips. */
const linkCitations = (s: string) => s.replace(/\[(\d{1,2})\](?!\()/g, "[$1](#src-$1)");

export function Message({ msg }: { msg: ChatMessage }) {
  if (msg.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-3xl bg-elev px-4 py-2.5">{msg.content}</div>
      </div>
    );
  }

  const waiting = msg.streaming && !msg.content;
  return (
    <div className="flex gap-3">
      <div className="mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full border border-line text-[10px] font-semibold text-accent">
        AI
      </div>
      <div className="min-w-0 flex-1">
        {waiting ? (
          <Thinking />
        ) : (
          <div className={`prose-chat ${msg.streaming ? "caret" : ""}`}>
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                a: ({ href, children }) =>
                  href?.startsWith("#src-") ? (
                    <a
                      className="cite"
                      href={href}
                      title={msg.sources?.find((s) => `#src-${s.n}` === href)?.title}
                      onClick={(e) => e.preventDefault()}
                    >
                      {children}
                    </a>
                  ) : (
                    <a href={href} target="_blank" rel="noreferrer">
                      {children}
                    </a>
                  ),
              }}
            >
              {linkCitations(msg.content)}
            </ReactMarkdown>
          </div>
        )}

        {msg.error && (
          <div className="mt-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-sm text-amber-200">
            {msg.error}
          </div>
        )}

        {!msg.streaming && msg.content && msg.sources && msg.sources.length > 0 && (
          <details className="mt-3 text-xs text-mute">
            <summary className="cursor-pointer select-none hover:text-ink">
              {msg.sources.length} source{msg.sources.length > 1 ? "s" : ""} retrieved
            </summary>
            <ol className="mt-2 space-y-1">
              {msg.sources.map((s) => (
                <li key={s.n} className="flex gap-2">
                  <span className="font-mono">[{s.n}]</span>
                  <span>{s.title}</span>
                </li>
              ))}
            </ol>
          </details>
        )}

        {msg.meta && !msg.streaming && <MetaLine meta={msg.meta} stopped={msg.stopped} />}
        {msg.stopped && !msg.meta && <div className="font-mono text-[11px] text-mute">■ stopped</div>}
      </div>
    </div>
  );
}

function MetaLine({ meta, stopped }: { meta: NonNullable<ChatMessage["meta"]>; stopped?: boolean }) {
  const label = { local: "local · SER9", cloud: "cloud", mock: "mock" }[meta.provider];
  const color = { local: "text-accent", cloud: "text-sky-300", mock: "text-amber-300" }[meta.provider];
  return (
    <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-mute">
      <span className={color}>● {label}</span>
      <span>{meta.model}</span>
      {meta.ttft_ms != null && <span>ttft {meta.ttft_ms}ms</span>}
      {meta.latency_ms != null && <span>{(meta.latency_ms / 1000).toFixed(1)}s</span>}
      {meta.output_tokens ? <span>{meta.output_tokens} tok</span> : null}
      {meta.fallback_reason && <span title={meta.fallback_reason}>↪ fell back from local</span>}
      {stopped && <span className="text-ink">■ stopped</span>}
    </div>
  );
}

function Thinking() {
  return (
    <div className="flex h-7 items-center gap-1" aria-label="Thinking">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-1.5 w-1.5 animate-bounce rounded-full bg-mute"
          style={{ animationDelay: `${i * 120}ms` }}
        />
      ))}
    </div>
  );
}

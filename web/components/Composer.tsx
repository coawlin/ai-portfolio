"use client";

import { useEffect, useRef } from "react";

export function Composer({
  value,
  onChange,
  onSend,
  onStop,
  busy = false,
}: {
  value: string;
  onChange: (text: string) => void;
  onSend: (text: string) => void;
  onStop: () => void;
  /** True while an answer is streaming: the visitor can keep typing, and Send becomes Stop. */
  busy?: boolean;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);

  // Auto-grow the textarea up to 200px, then scroll.
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [value]);

  const submit = () => {
    const t = value.trim();
    if (t && !busy) onSend(t);
  };

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pb-4">
      <div className="flex items-end gap-2 rounded-3xl border border-line bg-panel px-4 py-3 focus-within:border-mute">
        <textarea
          ref={ref}
          rows={1}
          value={value}
          maxLength={1500}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            // Enter sends, Shift+Enter adds a newline, and IME composition (e.g. Chinese input) is respected.
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          placeholder="Ask anything about Coaw's work"
          className="max-h-[200px] flex-1 resize-none bg-transparent py-1 leading-6 outline-none placeholder:truncate placeholder:text-mute"
        />
        {busy ? (
          <button
            onClick={onStop}
            aria-label="Stop generating"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-ink text-bg"
          >
            <span className="h-3 w-3 rounded-sm bg-bg" />
          </button>
        ) : (
          <button
            onClick={submit}
            disabled={!value.trim()}
            aria-label="Send"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-ink text-bg disabled:opacity-30"
          >
            ↑
          </button>
        )}
      </div>
      <p className="mt-2 text-center text-[11px] text-mute">
        AI answers are generated from Coaw&apos;s resume and notes and can make mistakes. Verify important details
        by email.
      </p>
    </div>
  );
}

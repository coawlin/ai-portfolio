import { readFileSync } from "node:fs";
import { join } from "node:path";

export type Section = { heading: string; text: string };

/**
 * Read a Markdown file from api/knowledge, the notes the chatbot answers from, so that pages and answers can't
 * disagree. Only call this while building: the files aren't part of the finished image.
 */
export function readNotes(file: string): Section[] {
  const path = join(process.cwd(), "..", "api", "knowledge", file);
  const [, ...sections] = readFileSync(path, "utf8").split(/^## /m);
  return sections.map((section) => {
    const [heading, ...body] = section.split("\n");
    return { heading: heading.trim(), text: body.join("\n").trim() };
  });
}

/** Fails the build when a note is renamed, rather than leaving a gap on the page. */
export function findNote(sections: Section[], start: string): Section {
  const found = sections.find((s) => s.heading.startsWith(start));
  if (!found) throw new Error(`No section starting with "${start}" in api/knowledge`);
  return found;
}

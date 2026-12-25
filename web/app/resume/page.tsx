import type { Metadata } from "next";
import Link from "next/link";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { findNote, readNotes, type Section } from "@/lib/knowledge";
import { PROFILE } from "@/lib/profile";

export const dynamic = "force-static"; // built once from the notes, so it's plain HTML with nothing to wait for

export const metadata: Metadata = {
  title: "Coaw Lin · Resume",
  description: `Resume of ${PROFILE.name}, ${PROFILE.title}, ${PROFILE.location}. Experience, skills and projects.`,
  alternates: { canonical: "/resume" },
  openGraph: { title: "Coaw Lin · Resume", url: "/resume" },
};

const DATES = /^Dates at .+?: (.+)\.$/m;

/** "Keysight: training and enablement" → the company once, with its dates and each piece of work under it. */
function byCompany(sections: Section[]) {
  const companies = new Map<string, Section[]>();
  for (const { heading, text } of sections) {
    const [company, work] = heading.split(": ");
    companies.set(company, [...(companies.get(company) ?? []), { heading: capitalize(work ?? ""), text }]);
  }
  return [...companies].map(([company, work]) => {
    const dates = work.map((w) => w.text.match(DATES)?.[1]).find(Boolean);
    if (!dates) throw new Error(`No "Dates at ${company}: ..." line in api/knowledge/experience.md`);
    return {
      // Headings get skimmed on their own, so they say it too when all the work there was on contract
      company: work.every((w) => w.text.startsWith("On contract")) ? `${company} (contract)` : company,
      dates,
      work: work.map((w) => ({ ...w, text: w.text.replace(DATES, "").trim() })),
    };
  });
}

const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export default function ResumePage() {
  const about = readNotes("about.md");
  const project = findNote(readNotes("projects.md"), "This portfolio chatbot: how it works");

  return (
    <main className="mx-auto max-w-3xl px-6 py-10 print:max-w-none print:p-0 print:text-black">
      <nav className="mb-8 text-sm print:hidden">
        <Link href="/" className="text-accent underline underline-offset-4">
          ← Ask my AI instead
        </Link>
      </nav>

      <header>
        <h1 className="text-3xl font-semibold tracking-tight">{PROFILE.name}</h1>
        <p className="mt-1 text-mute print:text-black">
          {PROFILE.title} · {PROFILE.location}
        </p>
        <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {PROFILE.links
            .filter((l) => l.href !== "/resume")
            .map((l) => (
              <li key={l.label}>
                {/* The address itself is the link text, so it survives printing and text-only readers */}
                <a href={l.href} className="text-accent underline underline-offset-4 print:text-black">
                  {l.href.replace(/^(mailto:|https:\/\/(www\.)?)/, "").replace(/\/$/, "")}
                </a>
              </li>
            ))}
        </ul>
      </header>

      <Part title="Summary">
        <Text>{findNote(about, "Summary").text}</Text>
      </Part>

      <Part title="Experience">
        {byCompany(readNotes("experience.md")).map(({ company, dates, work }) => (
          <section key={company} className="mt-5">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <h3 className="text-lg font-semibold">{company}</h3>
              <p className="text-sm text-mute print:text-black">{dates}</p>
            </div>
            {work.map((w) => (
              <div key={w.heading} className="mt-2 break-inside-avoid">
                <h4 className="font-medium text-mute print:text-black">{w.heading}</h4>
                <Text>{w.text}</Text>
              </div>
            ))}
          </section>
        ))}
      </Part>

      <Part title="Skills">
        {readNotes("skills.md").map((s) => (
          <div key={s.heading} className="mt-3 break-inside-avoid">
            <h3 className="font-medium text-mute print:text-black">{s.heading}</h3>
            <Text>{s.text}</Text>
          </div>
        ))}
      </Part>

      <Part title="Projects">
        <h3 className="font-medium text-mute print:text-black">This portfolio chatbot</h3>
        <Text>{project.text}</Text>
      </Part>

      <Part title="Background">
        <Text>{findNote(about, "Background").text}</Text>
      </Part>
    </main>
  );
}

function Part({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-9 print:mt-5">
      <h2 className="mb-2 border-b border-line pb-1 text-xl font-semibold print:border-black">{title}</h2>
      {children}
    </section>
  );
}

function Text({ children }: { children: string }) {
  return (
    <div className="prose-chat print:[&_a]:text-black">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  );
}

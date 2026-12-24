import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "./globals.css";

export const metadata: Metadata = {
  title: "Coaw Lin · AI Engineer Portfolio",
  description:
    "Chat with an AI about Coaw Lin's experience. Self-hosted RAG on k3s with local LLM inference and cloud fallback.",
  metadataBase: new URL("https://coawlin.dev"),
  openGraph: {
    title: "Coaw Lin · Ask my AI anything",
    description: "Lead Software Engineer @ JPMC building AI products. Ask the portfolio chatbot.",
    url: "https://coawlin.dev",
  },
};

export const viewport: Viewport = { themeColor: "#0f0f10" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}

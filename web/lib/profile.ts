export const PROFILE = {
  name: "Coaw Lin",
  title: "Lead Software Engineer @ JPMorgan Chase",
  sidebarTitle: "Lead Software Engineer @ JPMC", // the full name gets cut off there
  location: "Singapore",
  email: "coawlin@gmail.com",
  links: [
    { label: "Resume", href: "/resume" },
    { label: "GitHub", href: "https://github.com/coawlin" },
    { label: "LinkedIn", href: "https://www.linkedin.com/in/coawlin/" },
    { label: "Email", href: "mailto:coawlin@gmail.com" },
  ],
};

export const SUGGESTIONS = [
  { title: "AI experience", prompt: "What has Coaw built with LLMs in production?" },
  { title: "Impact", prompt: "What measurable impact has he delivered in recent roles?" },
  { title: "How this site works", prompt: "How does this portfolio chatbot work under the hood?" },
];

export const SIDEBAR_TOPICS = [
  { label: "Experience", prompt: "Give me a quick summary of Coaw's work experience." },
  { label: "Projects", prompt: "What projects has Coaw worked on?" },
  { label: "Skills", prompt: "What are Coaw's core technical skills?" },
  { label: "Background", prompt: "How did Coaw go from electrical engineering to AI?" },
  { label: "Contact", prompt: "How can I get in touch with Coaw?" },
];

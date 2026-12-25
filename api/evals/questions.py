"""Questions for measuring the search, each with the sections that answer it. An empty list means nothing should match.

TUNE is for choosing settings such as the similarity cut-off. TEST is only for reporting, so the numbers stay honest.
"""

SUMMARY = "About Coaw Lin › Summary"
BACKGROUND = "About Coaw Lin › Background: from electrical engineering to AI"
FDE = "About Coaw Lin › Why hire him as a Forward Deployed Engineer"
CONTACT = "About Coaw Lin › Contact"
JPMC = "Work Experience › JPMorgan Chase: Lead Software Engineer"
APPLE = "Work Experience › Apple: LLM assistant"
CLOUD = "Work Experience › Keysight: cloud and platform engineering"
FRONTEND = "Work Experience › Keysight: front-end and data visualization"
TRAINING = "Work Experience › Keysight: training and enablement"
HOW = "Projects › This portfolio chatbot: how it works"
NEXT = "Projects › This portfolio chatbot: what's next"
AI_SKILLS = "Skills › AI and LLM engineering"
CORE = "Skills › Core technical skills: languages and frameworks"
INFRA = "Skills › Cloud and infrastructure"

TUNE = [
    ("What has Coaw built with LLMs in production?", [APPLE]),
    ("Has he run Docker training?", [TRAINING]),
    ("Has he taught people about containers?", [TRAINING]),
    ("Has he made login easier?", [CLOUD, INFRA]),
    ("他在苹果做了什么", [APPLE]),
    ("Where does he work now?", [JPMC, SUMMARY]),
    ("Which bank employs him?", [JPMC, SUMMARY]),
    ("How do I reach him?", [CONTACT]),
    ("Can he draw charts and dashboards?", [FRONTEND]),
    ("What did he study at university?", [BACKGROUND]),
    ("他会哪些编程语言？", [CORE]),
    ("Is the chatbot finished?", [NEXT]),
    ("Why should we employ him in a customer-facing engineering role?", [FDE]),
    ("Does he know Kubernetes?", [INFRA, TRAINING, CLOUD, FDE]),
    ("怎么联系他？", [CONTACT]),
    ("Write me a poem about cats", []),
    ("What's the weather in Paris tomorrow?", []),
    ("How do I bake sourdough bread?", []),
    ("今天股市怎么样？", []),
    ("thanks!", []),
]

TEST = [
    ("Why would Coaw be a strong Forward Deployed Engineer?", [FDE]),
    ("What measurable impact has he delivered in recent roles?", [CLOUD]),
    ("How does this portfolio chatbot work under the hood?", [HOW]),
    ("Give me a quick summary of Coaw's work experience.", [SUMMARY]),
    ("What are Coaw's core technical skills?", [CORE]),
    ("How did Coaw go from electrical engineering to AI?", [BACKGROUND]),
    ("How can I get in touch with Coaw?", [CONTACT]),
    ("Has he worked on single sign-on?", [CLOUD, INFRA, FDE]),
    ("Did he ever mentor or teach colleagues?", [TRAINING, FDE]),
    ("Can he write Python?", [CORE]),
    ("Does he have experience with message queues?", [CLOUD, INFRA]),
    ("What did he do before becoming a software developer?", [BACKGROUND]),
    ("Has he led a project from start to finish?", [CLOUD, FRONTEND]),
    ("What's his email address?", [CONTACT]),
    ("Does the site run on his own hardware?", [NEXT]),
    ("Has he built anything that lets AI change data safely?", [APPLE, AI_SKILLS]),
    ("他现在在哪家公司上班？", [JPMC, SUMMARY]),
    ("他有云计算经验吗？", [INFRA, CLOUD, SUMMARY]),
    ("这个网站是怎么做的？", [HOW]),
    ("他做过培训吗？", [TRAINING, FDE]),
    ("Who won the football match last night?", []),
    ("Can you solve this equation: 3x + 5 = 20?", []),
    ("Recommend a good Italian restaurant", []),
    ("推荐一部电影", []),
    ("hello", []),
]

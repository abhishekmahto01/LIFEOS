/**
 * Portfolio content — the single source of truth for the portfolio page.
 *
 * Rules:
 * - Only real work and real numbers. No invented metrics.
 * - An empty string / empty array hides that piece of UI.
 * - A project with `draft: true` is not rendered until its details are filled in.
 */

export const PROFILE = {
  name: "Abhishek Kumar",
  shortName: "Abhishek",
  headline: "Data Science & AI Engineering",
  roles: ["Data Science", "AI Engineering", "Full-Stack"],
  summary:
    "I turn data into decisions and business workflows into working products — now building toward production machine learning and AI agents.",
  location: "Noida, India",
  availability: "Open to Data Science, AI Engineering and full-stack roles",
  email: "mahtoabhi07@gmail.com",
  githubUser: "abhishekmahto01",
  githubUrl: "https://github.com/abhishekmahto01",
  linkedinUrl: "https://www.linkedin.com/in/abhishekmahto01/",
  resumeUrl: "", // TODO: link to your resume PDF
  portrait: "/portfolio/user_portrait.jpg",
  lifeosUrl: "/login",
};

/**
 * Featured projects, in display order.
 * badge: "Personal" | "Work" | "Freelance"
 * links: only non-empty URLs are shown.
 */
export const FEATURED_PROJECTS = [
  {
    id: "lifeos",
    title: "LifeOS",
    badge: "Personal",
    pitch: "A full-stack personal operating system that runs my daily discipline, job search and social media publishing.",
    problem:
      "My habits, job applications and content lived in separate apps, and posting one video to three platforms meant three manual uploads.",
    built: [
      "Social Media Hub: one upload publishes to YouTube, Instagram Reels and Facebook Pages through their official OAuth APIs",
      "Resumable YouTube uploads, idempotent retries and OAuth tokens encrypted at rest",
      "Discipline tracker with daily scores, streaks, a month matrix and a year heatmap",
      "Job application tracker with an activity timeline",
      "JWT authentication with role- and module-based permissions, covered by 230 backend tests",
    ],
    stack: ["Python", "Flask", "PostgreSQL", "React", "Vite", "OAuth 2.0", "pytest"],
    role: "Solo — design, backend, frontend and testing",
    next: "Next: an AI Content Studio where agents write, voice and render short mythology videos for my review before publishing.",
    links: {
      live: "https://lifeos-frontend-6s25.onrender.com/",
      liveLabel: "Live app",
      github: "https://github.com/abhishekmahto01/LIFEOS",
    },
  },
  {
    id: "gocompliance-crm",
    title: "GoCompliance CRM",
    badge: "Work",
    pitch: "A multi-company CRM and operations platform for compliance, legal, tax and corporate-services firms.",
    problem:
      "Sales, operations and accounts teams handed client work to each other by hand, with no single view of an application's status or documents.",
    built: [
      "Multi-company, multi-department setup with hierarchical role-based access control",
      "Automated workflow handoffs between Sales, Operations and Accounts & Finance",
      "Client application tracking, document tracking and analytics",
    ],
    stack: ["Python", "FastAPI", "PostgreSQL", "React", "TypeScript"],
    role: "Built at GoCompliance", // TODO: your exact contribution
    next: "",
    // Company product: no code or screenshots are shared; the live link is its login page.
    links: { live: "https://workflow.gocompliances.com/login", liveLabel: "Live app (login)", github: "" },
  },
  {
    id: "entrepreneurcell-website",
    title: "Entrepreneurcell Website",
    badge: "Work",
    pitch:
      "The public website of Entrepreneurcell, an online company-registration and compliance services firm — and the front door to the GoCompliance CRM.",
    problem:
      "Prospective clients needed one place to understand each registration or filing and enquire, while existing clients and staff needed a way into the CRM.",
    built: [
      "Service pages for each registration and filing — GST, FSSAI, trademark, ISO, LLP, MSME and more",
      "Enquiry forms that capture leads for the sales team",
      "Client and employee login entry that hands off to the GoCompliance CRM",
      "Blog and video sections for compliance guidance",
    ],
    stack: ["HTML", "CSS", "JavaScript"], // TODO: add the backend (PHP?) if you built it
    role: "", // TODO: your role, e.g. "Built and maintain the website"
    next: "",
    links: { live: "https://entrepreneurcell.com/", liveLabel: "Live site", github: "" },
  },
  {
    id: "marketing-crm",
    title: "Marketing CRM",
    badge: "Personal", // TODO: Personal / Work / Freelance
    draft: true, // TODO: fill in the fields below, then delete this line
    pitch: "", // TODO: who uses it and for what
    problem: "",
    built: [], // TODO: 3–4 bullets
    stack: [], // TODO
    role: "",
    next: "",
    links: { live: "", github: "" }, // TODO
  },
];

/** Data science and ML work, each linking to its public repository. */
export const DATA_LAB = [
  {
    title: "DS-365",
    desc: "365 days of daily data science and machine learning practice.",
    tag: "Jupyter",
    url: "https://github.com/abhishekmahto01/DS-365",
  },
  {
    title: "ML Algorithms",
    desc: "Notebooks implementing core machine learning algorithms.",
    tag: "Jupyter",
    url: "https://github.com/abhishekmahto01/ML_Algorithms",
  },
  {
    title: "Rock vs Mine Prediction",
    desc: "Classifies sonar signals as rock or mine.",
    tag: "Classification",
    url: "https://github.com/abhishekmahto01/Rock-vs-Mine-Prediction",
  },
  {
    title: "Car Price Prediction",
    desc: "Predicts used-car prices from vehicle details.",
    tag: "Regression",
    url: "https://github.com/abhishekmahto01/car-price-prediction-system",
  },
  {
    title: "Zomato Data Analysis",
    desc: "Exploratory analysis of the Zomato restaurants dataset.",
    tag: "EDA",
    url: "https://github.com/abhishekmahto01/Zomato-Data-Analysis",
  },
  {
    title: "COVID-19 Data Analysis",
    desc: "Case study and charts on the COVID-19 dataset.",
    tag: "EDA",
    url: "https://github.com/abhishekmahto01/covid_19-Data_Analysis",
  },
];

export const EXPERIENCE = [
  {
    role: "Research & Development", // TODO: exact title from your offer letter
    company: "GoCompliance",
    period: "Jul 2026 – Present",
    location: "Noida",
    points: [
      "Research and analyse new licenses and their regulatory process flows",
      "Document end-to-end compliance workflows and identify vendors for each process",
    ],
  },
  {
    role: "Database Developer & Data Analyst",
    company: "IntelliSYNC",
    period: "May 2025 – Jun 2026", // TODO: confirm your last month
    location: "Noida",
    points: [
      "Worked with live production MySQL databases: queries, data handling and maintenance",
      "Built reports and analysis for TNA (Time & Action) and supply-chain tracking in the garment industry",
    ],
  },
];

export const EDUCATION = {
  degree: "B.Tech, Computer Software Engineering",
  school: "SAGE University, Bhopal",
  period: "2022 – 2025",
};

export const SKILLS = [
  { group: "Data & ML", items: ["Python", "Pandas", "NumPy", "Scikit-learn", "SQL", "Power BI", "Excel"] },
  { group: "Backend", items: ["Flask", "FastAPI", "REST APIs", "OAuth 2.0", "PostgreSQL", "MySQL"] },
  { group: "Frontend", items: ["React", "TypeScript", "Vite", "HTML & CSS"] },
  { group: "Learning now", items: ["Machine Learning", "LLMs", "AI Agents"] },
  { group: "Tools", items: ["Git", "GitHub", "pytest"] },
];

/** Repositories shown in the live GitHub section, in this order. Never list company repos. */
export const GITHUB_REPOS = [
  "LIFEOS",
  "DS-365",
  "ML_Algorithms",
  "Rock-vs-Mine-Prediction",
  "car-price-prediction-system",
  "Zomato-Data-Analysis",
];

export const NOW = [
  {
    label: "Building",
    title: "LifeOS Content Studio",
    desc: "AI agents that research, script, voice and render short mythology videos — reviewed by me before they publish.",
  },
  {
    label: "Learning",
    title: "DS-365",
    desc: "Daily data science and machine learning practice, from statistics to model evaluation.",
  },
];

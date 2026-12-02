import { ArrowRight } from "lucide-react";
import { GithubIcon } from "./BrandIcons";
import { PROFILE } from "../data/portfolioData";

const FACTS = [
  { label: "Focus", value: "Machine Learning & AI agents" },
  { label: "Core stack", value: "Python · SQL · React" },
  { label: "Experience", value: "GoCompliance · IntelliSYNC" },
];

export default function Hero() {
  return (
    <section id="top" className="pf-hero" aria-labelledby="pf-hero-title">
      <div className="pf-hero-media" aria-hidden="true">
        <img src={PROFILE.portrait} alt="" fetchpriority="high" />
      </div>

      <div className="pf-container pf-hero-inner">
        <div className="pf-hero-copy">
          <p className="pf-eyebrow">
            {PROFILE.name} · {PROFILE.location}
          </p>

          <h1 id="pf-hero-title" className="pf-hero-title">
            Data Science &amp; <span className="pf-accent">AI Engineering</span>
          </h1>

          <ul className="pf-role-chips" aria-label="Focus areas">
            {PROFILE.roles.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>

          <p className="pf-hero-summary">{PROFILE.summary}</p>

          <div className="pf-hero-ctas">
            <a className="pf-btn pf-btn-primary" href="#projects">
              View projects <ArrowRight size={16} aria-hidden="true" />
            </a>
            <a className="pf-btn pf-btn-ghost" href={PROFILE.githubUrl} target="_blank" rel="noreferrer">
              <GithubIcon size={16} /> GitHub
            </a>
            <a className="pf-btn pf-btn-link" href="#contact">
              Get in touch
            </a>
          </div>

          <p className="pf-availability">
            <span className="pf-status-dot" aria-hidden="true" />
            {PROFILE.availability}
          </p>
        </div>

        <dl className="pf-hero-facts">
          {FACTS.map((f) => (
            <div key={f.label}>
              <dt>{f.label}</dt>
              <dd>{f.value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

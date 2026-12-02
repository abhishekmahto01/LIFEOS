import { Mail } from "lucide-react";
import { PROFILE } from "../data/portfolioData";
import { GithubIcon, LinkedinIcon } from "./BrandIcons";

export default function Contact() {
  return (
    <section id="contact" className="pf-section" aria-labelledby="pf-contact-title">
      <div className="pf-container">
        <div className="pf-contact" data-reveal>
          <p className="pf-eyebrow">
            <span className="pf-accent">07</span> / Contact
          </p>
          <h2 id="pf-contact-title" className="pf-contact-title">
            Let&apos;s build something with data.
          </h2>
          <p className="pf-section-lede">
            {PROFILE.availability} — and freelance projects in dashboards, automation and web apps.
          </p>
          <div className="pf-contact-actions">
            <a className="pf-btn pf-btn-primary" href={`mailto:${PROFILE.email}`}>
              <Mail size={16} aria-hidden="true" /> {PROFILE.email}
            </a>
            <a className="pf-btn pf-btn-ghost" href={PROFILE.linkedinUrl} target="_blank" rel="noreferrer">
              <LinkedinIcon size={16} /> LinkedIn
            </a>
            <a className="pf-btn pf-btn-ghost" href={PROFILE.githubUrl} target="_blank" rel="noreferrer">
              <GithubIcon size={16} /> GitHub
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}

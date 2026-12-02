import { ExternalLink, Lock } from "lucide-react";
import { GithubIcon } from "./BrandIcons";
import { FEATURED_PROJECTS } from "../data/portfolioData";
import SectionHeader from "./SectionHeader";

function ProjectCard({ project, index }) {
  const { live, liveLabel, github } = project.links || {};
  const isWork = project.badge === "Work";

  return (
    <article className="pf-project" data-reveal aria-labelledby={`pf-project-${project.id}`}>
      <div className="pf-project-main">
        <div className="pf-project-meta">
          <span className="pf-project-index">{String(index + 1).padStart(2, "0")}</span>
          <span className={`pf-badge ${isWork ? "is-work" : ""}`}>{project.badge} project</span>
        </div>

        <h3 id={`pf-project-${project.id}`} className="pf-project-title">
          {project.title}
        </h3>
        <p className="pf-project-pitch">{project.pitch}</p>

        {project.problem && (
          <p className="pf-project-problem">
            <span>Problem</span>
            {project.problem}
          </p>
        )}

        {project.built?.length > 0 && (
          <ul className="pf-project-built">
            {project.built.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        )}
      </div>

      <aside className="pf-project-side">
        {project.stack?.length > 0 && (
          <div>
            <h4 className="pf-side-label">Stack</h4>
            <ul className="pf-chips">
              {project.stack.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </div>
        )}

        {project.role && (
          <div>
            <h4 className="pf-side-label">Role</h4>
            <p className="pf-side-text">{project.role}</p>
          </div>
        )}

        {project.next && <p className="pf-project-next">{project.next}</p>}

        <div className="pf-project-links">
          {live && (
            <a className="pf-btn pf-btn-primary pf-btn-sm" href={live} target="_blank" rel="noreferrer">
              {liveLabel || "Live site"} <ExternalLink size={14} aria-hidden="true" />
            </a>
          )}
          {github && (
            <a className="pf-btn pf-btn-ghost pf-btn-sm" href={github} target="_blank" rel="noreferrer">
              <GithubIcon size={14} /> Code
            </a>
          )}
          {isWork && !github && (
            <p className="pf-private-note">
              <Lock size={13} aria-hidden="true" /> Company product — code is private
            </p>
          )}
        </div>
      </aside>
    </article>
  );
}

export default function Projects() {
  const projects = FEATURED_PROJECTS.filter((p) => !p.draft);

  return (
    <section id="projects" className="pf-section" aria-labelledby="pf-projects-title">
      <div className="pf-container">
        <SectionHeader
          id="pf-projects-title"
          index="01"
          eyebrow="Projects"
          title="Products I've built"
          lede="Real systems used for real work — from a multi-company CRM to my own operating system for life and content."
        />
        <div className="pf-project-list">
          {projects.map((p, i) => (
            <ProjectCard key={p.id} project={p} index={i} />
          ))}
        </div>
      </div>
    </section>
  );
}

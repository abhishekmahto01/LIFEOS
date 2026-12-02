import { GraduationCap } from "lucide-react";
import { EXPERIENCE, EDUCATION } from "../data/portfolioData";
import SectionHeader from "./SectionHeader";

export default function Experience() {
  return (
    <section id="experience" className="pf-section" aria-labelledby="pf-exp-title">
      <div className="pf-container">
        <SectionHeader id="pf-exp-title" index="03" eyebrow="Experience" title="Where I've worked" />

        <ol className="pf-timeline" data-reveal>
          {EXPERIENCE.map((job) => (
            <li key={job.company} className="pf-timeline-item">
              <div className="pf-timeline-head">
                <h3>
                  {job.role} <span className="pf-muted">· {job.company}</span>
                </h3>
                <p className="pf-timeline-period">
                  {job.period} · {job.location}
                </p>
              </div>
              <ul>
                {job.points.map((pt) => (
                  <li key={pt}>{pt}</li>
                ))}
              </ul>
            </li>
          ))}
        </ol>

        <div className="pf-education" data-reveal>
          <GraduationCap size={20} aria-hidden="true" />
          <div>
            <p className="pf-education-degree">{EDUCATION.degree}</p>
            <p className="pf-muted">
              {EDUCATION.school} · {EDUCATION.period}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

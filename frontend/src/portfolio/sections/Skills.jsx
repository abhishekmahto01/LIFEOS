import { SKILLS } from "../data/portfolioData";
import SectionHeader from "./SectionHeader";

export default function Skills() {
  return (
    <section id="skills" className="pf-section" aria-labelledby="pf-skills-title">
      <div className="pf-container">
        <SectionHeader id="pf-skills-title" index="04" eyebrow="Skills" title="What I work with" />
        <dl className="pf-skill-groups" data-reveal>
          {SKILLS.map((g) => (
            <div key={g.group} className="pf-skill-row">
              <dt>{g.group}</dt>
              <dd>
                <ul className="pf-chips">
                  {g.items.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

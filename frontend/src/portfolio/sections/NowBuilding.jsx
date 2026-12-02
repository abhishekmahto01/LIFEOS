import { NOW } from "../data/portfolioData";
import SectionHeader from "./SectionHeader";

export default function NowBuilding() {
  return (
    <section id="now" className="pf-section pf-section-tight" aria-labelledby="pf-now-title">
      <div className="pf-container">
        <SectionHeader id="pf-now-title" index="06" eyebrow="Now" title="What I'm working on" />
        <ul className="pf-now-grid" data-reveal>
          {NOW.map((n) => (
            <li key={n.title} className="pf-now-card">
              <span className="pf-now-label">
                <span className="pf-status-dot" aria-hidden="true" />
                {n.label}
              </span>
              <h3>{n.title}</h3>
              <p>{n.desc}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

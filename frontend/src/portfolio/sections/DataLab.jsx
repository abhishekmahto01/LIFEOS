import { ArrowUpRight } from "lucide-react";
import { DATA_LAB } from "../data/portfolioData";
import SectionHeader from "./SectionHeader";

export default function DataLab() {
  return (
    <section id="data-lab" className="pf-section" aria-labelledby="pf-lab-title">
      <div className="pf-container">
        <SectionHeader
          id="pf-lab-title"
          index="02"
          eyebrow="Data Lab"
          title="Data science & ML work"
          lede="Analysis and modelling notebooks — the groundwork for the ML and AI systems I'm building next."
        />
        <ul className="pf-lab-grid" data-reveal>
          {DATA_LAB.map((item) => (
            <li key={item.title}>
              <a className="pf-lab-card" href={item.url} target="_blank" rel="noreferrer">
                <span className="pf-lab-tag">{item.tag}</span>
                <span className="pf-lab-title">
                  {item.title}
                  <ArrowUpRight size={16} aria-hidden="true" />
                </span>
                <span className="pf-lab-desc">{item.desc}</span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

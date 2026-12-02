import { useEffect, useState } from "react";
import { Menu, X, Zap } from "lucide-react";
import { PROFILE } from "../data/portfolioData";

const LINKS = [
  { href: "#projects", label: "Projects" },
  { href: "#data-lab", label: "Data Lab" },
  { href: "#experience", label: "Experience" },
  { href: "#skills", label: "Skills" },
  { href: "#github", label: "GitHub" },
  { href: "#contact", label: "Contact" },
];

export default function Nav() {
  const [scrolled, setScrolled] = useState(() => typeof window !== "undefined" && window.scrollY > 24);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header className={`pf-nav ${scrolled || open ? "is-solid" : ""}`}>
      <div className="pf-container pf-nav-inner">
        <a href="#top" className="pf-brand" onClick={() => setOpen(false)}>
          {PROFILE.shortName}
          <span className="pf-brand-dot" aria-hidden="true" />
        </a>

        <nav className={`pf-nav-links ${open ? "is-open" : ""}`} aria-label="Sections">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} onClick={() => setOpen(false)}>
              {l.label}
            </a>
          ))}
        </nav>

        <div className="pf-nav-actions">
          {PROFILE.resumeUrl && (
            <a className="pf-btn pf-btn-ghost pf-btn-sm" href={PROFILE.resumeUrl} target="_blank" rel="noreferrer">
              Resume
            </a>
          )}
          <a className="pf-btn pf-btn-ghost pf-btn-sm pf-lifeos" href={PROFILE.lifeosUrl}>
            <Zap size={14} aria-hidden="true" /> LifeOS
          </a>
          <button
            type="button"
            className="pf-menu-toggle"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </div>
    </header>
  );
}

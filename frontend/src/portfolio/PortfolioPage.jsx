import { useEffect } from "react";
import Nav from "./sections/Nav";
import Hero from "./sections/Hero";
import Projects from "./sections/Projects";
import DataLab from "./sections/DataLab";
import Experience from "./sections/Experience";
import Skills from "./sections/Skills";
import GitHubActivity from "./sections/GitHubActivity";
import NowBuilding from "./sections/NowBuilding";
import Contact from "./sections/Contact";
import Footer from "./sections/Footer";
import "./PortfolioPage.css";

function useRevealOnScroll() {
  useEffect(() => {
    const root = document.querySelector(".pf-root");
    if (!root || !("IntersectionObserver" in window)) return undefined;
    const els = root.querySelectorAll("[data-reveal]");
    root.classList.add("pf-reveal-armed");
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.06 }
    );
    els.forEach((el) => io.observe(el));
    return () => {
      io.disconnect();
      root.classList.remove("pf-reveal-armed");
    };
  }, []);
}

export default function PortfolioPage() {
  useRevealOnScroll();

  return (
    <div className="pf-root">
      <a className="pf-skip-link" href="#projects">
        Skip to projects
      </a>
      <Nav />
      <main>
        <Hero />
        <Projects />
        <DataLab />
        <Experience />
        <Skills />
        <GitHubActivity />
        <NowBuilding />
        <Contact />
      </main>
      <Footer />
    </div>
  );
}

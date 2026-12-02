import { PROFILE } from "../data/portfolioData";

export default function Footer() {
  return (
    <footer className="pf-footer">
      <div className="pf-container pf-footer-inner">
        <p>
          © {new Date().getFullYear()} {PROFILE.name}
        </p>
        <p>
          Built with React · Data from GitHub ·{" "}
          <a href={PROFILE.lifeosUrl}>Open LifeOS</a>
        </p>
      </div>
    </footer>
  );
}

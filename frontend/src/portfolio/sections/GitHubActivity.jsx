import { useEffect, useState } from "react";
import { ArrowUpRight, Star } from "lucide-react";
import { GITHUB_REPOS, PROFILE } from "../data/portfolioData";
import { GithubIcon } from "./BrandIcons";
import SectionHeader from "./SectionHeader";

const CACHE_KEY = "pf-github-repos-v1";
const LANGUAGE_COLORS = {
  Python: "#3572A5",
  JavaScript: "#f1e05a",
  TypeScript: "#3178c6",
  "Jupyter Notebook": "#DA5B0B",
  HTML: "#e34c26",
};

function readCache() {
  try {
    const raw = sessionStorage.getItem(CACHE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function updatedLabel(iso) {
  const days = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000));
  if (days === 0) return "updated today";
  if (days === 1) return "updated yesterday";
  if (days < 30) return `updated ${days} days ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `updated ${months} month${months > 1 ? "s" : ""} ago`;
  const years = Math.floor(months / 12);
  return `updated ${years} year${years > 1 ? "s" : ""} ago`;
}

// Shown when the GitHub API is unreachable or rate-limited (60 requests/hour per IP).
const FALLBACK = GITHUB_REPOS.map((name) => ({
  name,
  url: `${PROFILE.githubUrl}/${name}`,
  description: "",
  language: "",
  stars: 0,
  updated: "",
}));

export default function GitHubActivity() {
  const [repos, setRepos] = useState(readCache);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (repos) return undefined;
    let cancelled = false;

    fetch(`https://api.github.com/users/${PROFILE.githubUser}/repos?sort=pushed&per_page=100`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`GitHub ${res.status}`))))
      .then((all) => {
        const picked = GITHUB_REPOS.map((name) => all.find((r) => r.name === name))
          .filter(Boolean)
          .map((r) => ({
            name: r.name,
            url: r.html_url,
            description: r.description || "",
            language: r.language || "",
            stars: r.stargazers_count || 0,
            updated: updatedLabel(r.pushed_at),
          }));
        if (cancelled) return;
        setRepos(picked);
        try {
          sessionStorage.setItem(CACHE_KEY, JSON.stringify(picked));
        } catch {
          // Storage unavailable (private mode) — fine, we just refetch next visit.
        }
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });

    return () => {
      cancelled = true;
    };
  }, [repos]);

  const list = repos || (failed ? FALLBACK : null);

  return (
    <section id="github" className="pf-section" aria-labelledby="pf-github-title">
      <div className="pf-container">
        <SectionHeader
          id="pf-github-title"
          index="05"
          eyebrow="GitHub"
          title="Code in public"
          lede="Live from my GitHub — the repositories behind the work above."
        />

        <div className="pf-github-graph" data-reveal>
          <img
            src={`https://ghchart.rshah.org/ff5500/${PROFILE.githubUser}`}
            alt={`GitHub contribution graph for ${PROFILE.githubUser}`}
            loading="lazy"
          />
        </div>

        {list ? (
          <ul className="pf-repo-grid">
            {list.map((r) => (
              <li key={r.name}>
                <a className="pf-repo-card" href={r.url} target="_blank" rel="noreferrer">
                  <span className="pf-repo-name">
                    <GithubIcon size={15} />
                    {r.name}
                    <ArrowUpRight size={15} aria-hidden="true" className="pf-repo-arrow" />
                  </span>
                  {r.description && <span className="pf-repo-desc">{r.description}</span>}
                  <span className="pf-repo-meta">
                    {r.language && (
                      <span>
                        <span
                          className="pf-lang-dot"
                          style={{ background: LANGUAGE_COLORS[r.language] || "#94a3b8" }}
                          aria-hidden="true"
                        />
                        {r.language}
                      </span>
                    )}
                    {r.stars > 0 && (
                      <span>
                        <Star size={12} aria-hidden="true" /> {r.stars}
                      </span>
                    )}
                    {r.updated && <span>{r.updated}</span>}
                  </span>
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <ul className="pf-repo-grid" aria-busy="true" aria-label="Loading repositories">
            {GITHUB_REPOS.map((name) => (
              <li key={name} className="pf-repo-skeleton" />
            ))}
          </ul>
        )}

        <a className="pf-btn pf-btn-ghost pf-github-more" href={PROFILE.githubUrl} target="_blank" rel="noreferrer">
          <GithubIcon size={16} /> View full profile
        </a>
      </div>
    </section>
  );
}

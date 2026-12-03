import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clapperboard,
  ExternalLink,
  Loader2,
  ShieldAlert,
  ShieldCheck,
  Pause,
  Play,
  RotateCcw,
  Sparkles,
  XCircle,
} from "lucide-react";
import { Youtube, Instagram, Facebook } from "../../components/social-media/PlatformIcons";
import SocialMediaNav from "../../components/social-media/SocialMediaNav";
import { socialMediaService } from "../../services/socialMediaService";
import "./SocialMedia.css";
import "./ContentStudio.css";

const BUSY_STATUSES = ["QUEUED", "SCRIPTING", "RENDERING", "APPROVED", "PUBLISHING"];
const STATUS_LABELS = {
  QUEUED: "Queued",
  SCRIPTING: "Writing script",
  RENDERING: "Rendering video",
  READY: "Ready for review",
  APPROVED: "Approved",
  PUBLISHING: "Publishing",
  PUBLISHED: "Published",
  REJECTED: "Rejected",
  FAILED: "Failed",
};
const PLATFORM_ICONS = { YOUTUBE: Youtube, INSTAGRAM: Instagram, FACEBOOK: Facebook };
const PLATFORM_NAMES = { YOUTUBE: "YouTube", INSTAGRAM: "Instagram", FACEBOOK: "Facebook" };

function errorText(err, fallback) {
  return err?.response?.data?.error || err?.response?.data?.message || err?.message || fallback;
}

/* ------------------------------------------------------------------ status */

function SetupStatus({ status }) {
  if (!status) return null;
  const items = [
    {
      ok: status.api_key_configured,
      label: "Claude API key",
      hint: "Add ANTHROPIC_API_KEY to backend/.env and restart LifeOS.",
    },
    { ok: status.can_render, label: "Video rendering on this Mac", hint: status.render_issue },
  ];
  const spendPct = status.monthly_budget_usd > 0 ? Math.min(100, (status.monthly_spend_usd / status.monthly_budget_usd) * 100) : 100;

  return (
    <div className="cs-status">
      {items.map((it) => (
        <div key={it.label} className={`cs-status-item ${it.ok ? "ok" : "bad"}`}>
          {it.ok ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
          <div>
            <strong>{it.label}</strong>
            {!it.ok && it.hint && <span>{it.hint}</span>}
          </div>
        </div>
      ))}
      <div className="cs-status-item cs-budget">
        <div>
          <strong>
            This month: ${status.monthly_spend_usd.toFixed(2)} of ${status.monthly_budget_usd.toFixed(2)}
          </strong>
          <div className="cs-budget-bar" aria-hidden="true">
            <span style={{ width: `${spendPct}%` }} />
          </div>
          <span>
            {status.model} · daily run at {String(status.daily_hour).padStart(2, "0")}:00 ({status.timezone})
          </span>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ series */

function SeriesCard({ series, onChanged, onGenerate, generating, canGenerate }) {
  const [chapter, setChapter] = useState(series.next_chapter);
  const [verse, setVerse] = useState(series.next_verse);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState(null);

  const save = async (changes) => {
    setSaving(true);
    setMessage(null);
    try {
      const res = await socialMediaService.updateStudioSeries(series.id, changes);
      onChanged(res.series);
    } catch (err) {
      setMessage(errorText(err, "Could not update the series."));
    } finally {
      setSaving(false);
    }
  };

  const pointerChanged = Number(chapter) !== series.next_chapter || Number(verse) !== series.next_verse;

  return (
    <div className="sm-panel-card cs-series">
      <div className="cs-series-head">
        <div>
          <div className="cs-kicker">Series</div>
          <h3>{series.title}</h3>
          <p className="cs-muted">
            Next video: <strong>गीता {series.next_chapter}.{series.next_verse}</strong>
            {!series.is_active && <span className="cs-paused"> · Paused</span>}
          </p>
        </div>
        <button
          type="button"
          className="sm-btn-primary"
          onClick={onGenerate}
          disabled={generating || !series.is_active || !canGenerate}
          title={canGenerate ? "" : "Finish the setup above first"}
        >
          {generating ? <Loader2 size={15} className="sm-spin" /> : <Sparkles size={15} />}
          <span>Generate next video now</span>
        </button>
      </div>

      <div className="cs-series-controls">
        <label className="cs-toggle">
          <input
            type="checkbox"
            checked={series.daily_auto}
            disabled={saving}
            onChange={(e) => save({ daily_auto: e.target.checked })}
          />
          <span>Make one video every morning</span>
        </label>

        <button
          type="button"
          className="sm-btn-secondary"
          disabled={saving}
          onClick={() => save({ is_active: !series.is_active })}
        >
          {series.is_active ? <Pause size={14} /> : <Play size={14} />}
          <span>{series.is_active ? "Pause series" : "Resume series"}</span>
        </button>

        <div className="cs-pointer">
          <span className="cs-muted">Start from</span>
          <input
            type="number"
            min="1"
            max="18"
            aria-label="Chapter"
            className="sm-form-input"
            value={chapter}
            onChange={(e) => setChapter(e.target.value)}
          />
          <span>.</span>
          <input
            type="number"
            min="1"
            aria-label="Verse"
            className="sm-form-input"
            value={verse}
            onChange={(e) => setVerse(e.target.value)}
          />
          <button
            type="button"
            className="sm-btn-secondary"
            disabled={saving || !pointerChanged}
            onClick={() => save({ next_chapter: Number(chapter), next_verse: Number(verse) })}
          >
            Save
          </button>
        </div>
      </div>
      {message && <p className="cs-error">{message}</p>}
    </div>
  );
}

/* ------------------------------------------------------------------ verification */

function VerificationBadge({ verification }) {
  if (!verification) return null;
  return verification.needs_review ? (
    <span className="cs-verify-badge warn">
      <ShieldAlert size={12} /> Needs check
    </span>
  ) : (
    <span className="cs-verify-badge ok">
      <ShieldCheck size={12} /> Verified
    </span>
  );
}

function VerificationPanel({ verification, storyKind }) {
  if (!verification) return null;
  const warn = verification.needs_review;
  return (
    <div className={`cs-verify ${warn ? "warn" : "ok"}`}>
      <div className="cs-verify-head">
        {warn ? <ShieldAlert size={16} /> : <ShieldCheck size={16} />}
        <strong>{warn ? "Fact-checker found problems" : "Fact-checked"}</strong>
        <span className="cs-muted">
          {storyKind === "true_story" ? "True story" : "Everyday story"} · {verification.searches || 0} web searches
          {verification.attempts > 1 ? ` · rewritten ${verification.attempts - 1}×` : ""}
        </span>
      </div>
      {verification.summary && <p>{verification.summary}</p>}
      {verification.issues?.length > 0 && (
        <ul className="cs-verify-issues">
          {verification.issues.map((issue, i) => (
            <li key={i}>
              {issue.scene > 0 && <strong>Scene {issue.scene}: </strong>}
              {issue.problem}
              {issue.fix && <span className="cs-muted"> — Fix: {issue.fix}</span>}
            </li>
          ))}
        </ul>
      )}
      {verification.sources?.length > 0 && (
        <ul className="cs-verify-sources">
          {verification.sources.map((src) => (
            <li key={src.url}>
              <a href={src.url} target="_blank" rel="noreferrer">
                {src.title || src.url} <ExternalLink size={11} />
              </a>
              {src.supports && <span className="cs-muted"> — {src.supports}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ review */

function VideoPlayer({ videoId }) {
  const [loaded, setLoaded] = useState({ id: null, url: null, error: null });

  useEffect(() => {
    let url = null;
    let ignore = false;
    socialMediaService
      .getStudioVideoBlob(videoId)
      .then((blob) => {
        if (ignore) return;
        url = URL.createObjectURL(blob);
        setLoaded({ id: videoId, url, error: null });
      })
      .catch((err) => {
        if (!ignore) setLoaded({ id: videoId, url: null, error: errorText(err, "Could not load the video.") });
      });
    return () => {
      ignore = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [videoId]);

  if (loaded.id !== videoId) {
    return (
      <div className="cs-player cs-player-loading">
        <Loader2 size={22} className="sm-spin" />
      </div>
    );
  }
  if (loaded.error) return <div className="cs-player cs-player-loading">{loaded.error}</div>;
  return <video className="cs-player" src={loaded.url} controls playsInline preload="metadata" />;
}

function ReviewPanel({ video, accounts, onUpdated }) {
  const [title, setTitle] = useState(video.title || "");
  const [description, setDescription] = useState(video.description || "");
  const [selected, setSelected] = useState(() => accounts.map((a) => a.id));
  const [busy, setBusy] = useState(null);
  const [message, setMessage] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const needsReview = Boolean(video.verification?.needs_review);

  const script = video.script || {};
  const isReady = video.status === "READY";
  const canRetry = ["READY", "FAILED", "REJECTED"].includes(video.status);

  const act = async (kind, fn) => {
    setBusy(kind);
    setMessage(null);
    try {
      const res = await fn();
      onUpdated(res.video);
    } catch (err) {
      setMessage(errorText(err, "Something went wrong."));
    } finally {
      setBusy(null);
    }
  };

  const approve = () => {
    const targets = accounts
      .filter((a) => selected.includes(a.id))
      .map((a) => ({ platform: a.platform.toUpperCase(), account_id: a.id }));
    act("approve", () =>
      socialMediaService.approveStudioVideo(video.id, { targets, title, description, confirm_unverified: confirmed })
    );
  };

  return (
    <div className="sm-panel-card cs-review">
      <div className="cs-review-head">
        <div>
          <div className="cs-kicker">गीता {video.chapter}.{video.verse}</div>
          <h3>{video.title || `Verse ${video.chapter}.${video.verse}`}</h3>
        </div>
        <span className={`cs-status-pill s-${video.status}`}>{STATUS_LABELS[video.status] || video.status}</span>
      </div>

      {BUSY_STATUSES.includes(video.status) && (
        <div className="cs-working">
          <Loader2 size={18} className="sm-spin" />
          <span>
            {video.status === "PUBLISHING" || video.status === "APPROVED"
              ? "Publishing to your accounts…"
              : "Making the video — this takes a minute or two."}
          </span>
        </div>
      )}

      {video.error_message && (
        <div className="cs-alert">
          <AlertTriangle size={16} />
          <span>{video.error_message}</span>
        </div>
      )}

      <div className="cs-review-body">
        {video.video_filename && <VideoPlayer videoId={video.id} />}

        <div className="cs-review-details">
          {video.sanskrit && <p className="cs-sanskrit">{video.sanskrit}</p>}
          {script.meaning_hi && <p className="cs-meaning">{script.meaning_hi}</p>}

          <VerificationPanel verification={video.verification} storyKind={script.story_kind} />

          {script.accuracy_notes && (
            <div className="cs-note">
              <strong>Check before publishing:</strong> {script.accuracy_notes}
            </div>
          )}

          {script.scenes?.length > 0 && (
            <details className="cs-scenes">
              <summary>Script ({script.scenes.length} scenes)</summary>
              <ol>
                {script.scenes.map((s, i) => (
                  <li key={i}>
                    <p>{s.narration}</p>
                    {s.on_screen_text && <span className="cs-muted">Caption: {s.on_screen_text}</span>}
                  </li>
                ))}
              </ol>
            </details>
          )}

          {video.publish_result?.length > 0 && (
            <ul className="cs-results">
              {video.publish_result.map((r) => {
                const Icon = PLATFORM_ICONS[r.platform] || Clapperboard;
                return (
                  <li key={`${r.platform}-${r.account_id}`}>
                    <Icon size={15} />
                    <span>{PLATFORM_NAMES[r.platform] || r.platform}:</span>
                    {r.publish_url ? (
                      <a href={r.publish_url} target="_blank" rel="noreferrer">
                        View post <ExternalLink size={12} />
                      </a>
                    ) : (
                      <span className="cs-muted">{r.publish_status}{r.error ? ` — ${r.error}` : ""}</span>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>

      {isReady && (
        <div className="cs-approve">
          <label className="cs-field">
            <span>Title ({title.length}/100)</span>
            <input className="sm-form-input" value={title} maxLength={100} onChange={(e) => setTitle(e.target.value)} />
          </label>
          <label className="cs-field">
            <span>Description</span>
            <textarea
              className="sm-form-textarea"
              rows={5}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </label>
          {video.hashtags && <p className="cs-muted">{video.hashtags}</p>}

          <fieldset className="cs-targets">
            <legend>Publish to</legend>
            {accounts.length === 0 && <p className="cs-muted">No connected accounts. Connect them in Connected Accounts.</p>}
            {accounts.map((a) => {
              const platform = a.platform.toUpperCase();
              const Icon = PLATFORM_ICONS[platform] || Clapperboard;
              return (
                <label key={a.id} className="cs-target">
                  <input
                    type="checkbox"
                    checked={selected.includes(a.id)}
                    onChange={(e) =>
                      setSelected((prev) => (e.target.checked ? [...prev, a.id] : prev.filter((id) => id !== a.id)))
                    }
                  />
                  <Icon size={16} />
                  <span>
                    {PLATFORM_NAMES[platform]} · {a.account_username ? `@${a.account_username}` : a.account_name}
                  </span>
                </label>
              );
            })}
          </fieldset>

          {needsReview && (
            <label className="cs-confirm">
              <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
              <span>I have checked the fact-checker's problems myself and this script is correct.</span>
            </label>
          )}
        </div>
      )}

      {message && <p className="cs-error">{message}</p>}

      <div className="cs-actions">
        {isReady && (
          <button
            type="button"
            className="sm-btn-primary"
            disabled={Boolean(busy) || selected.length === 0 || !title.trim() || (needsReview && !confirmed)}
            onClick={approve}
          >
            {busy === "approve" ? <Loader2 size={15} className="sm-spin" /> : <CheckCircle2 size={15} />}
            <span>Approve &amp; publish</span>
          </button>
        )}
        {canRetry && (
          <button
            type="button"
            className="sm-btn-secondary"
            disabled={Boolean(busy)}
            onClick={() => act("regenerate", () => socialMediaService.regenerateStudioVideo(video.id))}
          >
            <RotateCcw size={14} />
            <span>Regenerate</span>
          </button>
        )}
        {(isReady || video.status === "FAILED") && (
          <button
            type="button"
            className="sm-btn-secondary cs-danger"
            disabled={Boolean(busy)}
            onClick={() => act("reject", () => socialMediaService.rejectStudioVideo(video.id))}
          >
            <XCircle size={14} />
            <span>Reject</span>
          </button>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ page */

export default function ContentStudio() {
  const [status, setStatus] = useState(null);
  const [series, setSeries] = useState([]);
  const [videos, setVideos] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState(null);

  const loadAll = useCallback(async () => {
    const [st, se, vi, ac] = await Promise.all([
      socialMediaService.getStudioStatus(),
      socialMediaService.getStudioSeries(),
      socialMediaService.getStudioVideos(),
      socialMediaService.getAccounts(),
    ]);
    return {
      status: st,
      series: se.series || [],
      videos: vi.videos || [],
      accounts: (ac.accounts || []).filter(
        (a) => a.connection_status === "ACTIVE" && ["YOUTUBE", "INSTAGRAM", "FACEBOOK"].includes(a.platform?.toUpperCase())
      ),
    };
  }, []);

  const apply = (data) => {
    setStatus(data.status);
    setSeries(data.series);
    setVideos(data.videos);
    setAccounts(data.accounts);
    setSelectedId((prev) => prev ?? data.videos[0]?.id ?? null);
  };

  useEffect(() => {
    let ignore = false;
    loadAll()
      .then((data) => {
        if (!ignore) apply(data);
      })
      .catch((err) => {
        if (!ignore) setError(errorText(err, "Could not load Content Studio."));
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, [loadAll]);

  const refresh = useCallback(() => {
    loadAll()
      .then(apply)
      .catch((err) => setError(errorText(err, "Could not refresh Content Studio.")));
  }, [loadAll]);

  // Poll while something is being made or published.
  const hasBusyVideo = videos.some((v) => BUSY_STATUSES.includes(v.status));
  useEffect(() => {
    if (!hasBusyVideo) return undefined;
    const timer = setInterval(refresh, 4000);
    return () => clearInterval(timer);
  }, [hasBusyVideo, refresh]);

  const startSeries = async () => {
    try {
      const res = await socialMediaService.startStudioSeries("bhagavad_gita");
      setSeries((prev) => [...prev.filter((s) => s.id !== res.series.id), res.series]);
    } catch (err) {
      setError(errorText(err, "Could not start the series."));
    }
  };

  const generate = async (seriesId) => {
    setGenerating(true);
    setError(null);
    try {
      const res = await socialMediaService.generateStudioVideo(seriesId);
      setSelectedId(res.video.id);
      refresh();
    } catch (err) {
      setError(errorText(err, "Could not start generating."));
    } finally {
      setGenerating(false);
    }
  };

  const updateVideo = (video) => {
    setVideos((prev) => prev.map((v) => (v.id === video.id ? video : v)));
    refresh();
  };

  const selected = useMemo(() => videos.find((v) => v.id === selectedId) || null, [videos, selectedId]);
  const canGenerate = Boolean(status?.api_key_configured && status?.can_render);

  return (
    <div className="sm-module-container">
      <SocialMediaNav activeTab="studio" onRefresh={refresh} loading={loading} />

      <div className="cs-intro">
        <Clapperboard size={22} />
        <div>
          <h2>Content Studio</h2>
          <p className="cs-muted">
            Every day, one Bhagavad Gita verse becomes a real-life story: written by AI, fact-checked with web
            search, voiced and rendered. Nothing is posted until you approve it.
          </p>
        </div>
      </div>

      {error && (
        <div className="cs-alert">
          <AlertTriangle size={16} />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="cs-working">
          <Loader2 size={18} className="sm-spin" /> Loading…
        </div>
      ) : (
        <>
          <SetupStatus status={status} />

          {series.length === 0 ? (
            <div className="sm-panel-card cs-empty">
              <h3>Start your first series</h3>
              <p className="cs-muted">
                Bhagavad Gita, verse by verse, in Hindi: one ~1-minute video a day, starting from chapter 1, verse 1.
              </p>
              <button type="button" className="sm-btn-primary" onClick={startSeries}>
                <Sparkles size={15} /> <span>Start Bhagavad Gita series</span>
              </button>
            </div>
          ) : (
            series.map((s) => (
              <SeriesCard
                key={`${s.id}-${s.next_chapter}-${s.next_verse}`}
                series={s}
                canGenerate={canGenerate}
                generating={generating}
                onGenerate={() => generate(s.id)}
                onChanged={(updated) => setSeries((prev) => prev.map((x) => (x.id === updated.id ? updated : x)))}
              />
            ))
          )}

          {videos.length > 0 && (
            <div className="cs-layout">
              <ul className="cs-video-list" aria-label="Videos">
                {videos.map((v) => (
                  <li key={v.id}>
                    <button
                      type="button"
                      className={`cs-video-item ${v.id === selectedId ? "active" : ""}`}
                      onClick={() => setSelectedId(v.id)}
                    >
                      <span className="cs-video-ref">गीता {v.chapter}.{v.verse}</span>
                      <span className="cs-video-title">{v.title || "Untitled"}</span>
                      <span className="cs-video-badges">
                        <span className={`cs-status-pill s-${v.status}`}>{STATUS_LABELS[v.status] || v.status}</span>
                        <VerificationBadge verification={v.verification} />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>

              {selected && (
                <ReviewPanel
                  key={`${selected.id}-${selected.status}`}
                  video={selected}
                  accounts={accounts}
                  onUpdated={updateVideo}
                />
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

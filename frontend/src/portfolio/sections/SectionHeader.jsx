export default function SectionHeader({ index, eyebrow, title, lede, id }) {
  return (
    <div className="pf-section-header" data-reveal>
      <p className="pf-eyebrow">
        <span className="pf-accent">{index}</span> / {eyebrow}
      </p>
      <h2 id={id} className="pf-section-title">
        {title}
      </h2>
      {lede && <p className="pf-section-lede">{lede}</p>}
    </div>
  );
}

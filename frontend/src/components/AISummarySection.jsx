export function AISummarySection({ data }) {
  if (!data) return null;

  return (
    <section className="card" aria-labelledby="ai-summary-heading">
      <h2 id="ai-summary-heading" className="card-title">
        AI Summary
      </h2>
      <div className="form-section">
        <h3 className="card-subtitle">Short Summary</h3>
        <p>{data.short || "—"}</p>
      </div>
      <div className="form-section">
        <h3 className="card-subtitle">Detailed Summary</h3>
        <p>{data.detailed || "—"}</p>
      </div>
      <div className="form-section">
        <h3 className="card-subtitle">Key Points</h3>
        {data.key_points && data.key_points.length > 0 ? (
          <ul className="list-disc list-inside text-muted">
            {data.key_points.map((p, i) => (
              <li key={i}>{p}</li>
            ))}
          </ul>
        ) : (
          <p className="text-muted">No key points identified.</p>
        )}
      </div>
      {data.disclaimer && (
        <p className="card-footer text-muted">
          {data.disclaimer}
        </p>
      )}
    </section>
  );
}

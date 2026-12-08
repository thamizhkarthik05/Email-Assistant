export function IntentDisplay({ intents }) {
  if (!intents) return null;

  return (
    <section className="card" aria-labelledby="intent-heading">
      <h2 id="intent-heading" className="card-title">
        Intent
      </h2>
      <p className="card-subtitle">
        {intents.primary?.charAt(0).toUpperCase() + intents.primary?.slice(1) ||
        "—"}
        {intents.secondary && intents.secondary.length > 0 ? (
          <>
            <span className="text-muted"> • Also: </span>
            {intents.secondary.map((i, idx) => (
              <span key={idx}>{i.charAt(0).toUpperCase() + i.slice(1)}</span>
            ))}
          </>
        ) : null}
      </p>
      <p className="text-muted">
        Confidence: {Math.round((intents.confidence || 0) * 100)}%
      </p>
      {intents.evidence && Object.entries(intents.evidence).map(
        ([intent, ev]) => (
          <p key={intent} className="text-muted text-xs">
            <strong>{intent.charAt(0).toUpperCase() + intent.slice(1)}:</strong>{" "}
            {ev}
          </p>
        )
      )}
    </section>
  );
}

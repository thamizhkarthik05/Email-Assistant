export function ActionItemsList({ items }) {
  if (!items || items.length === 0) {
    return (
      <section className="card" aria-labelledby="action-items-heading">
        <h2 id="action-items-heading" className="card-title">
          Action Items
        </h2>
        <p className="text-muted">No action items detected.</p>
      </section>
    );
  }

  return (
    <section className="card" aria-labelledby="action-items-heading">
      <h2 id="action-items-heading" className="card-title">
        Action Items
      </h2>
      <ul className="list-disc list-inside text-muted">
        {items.map((item, idx) => (
          <li key={idx} className="mb-2">
            <strong>{item.description}</strong>{" "}
            {item.responsible && (
              <span className="text-muted">({item.responsible})</span>
            )}
            {item.deadline && (
              <span className="text-muted">— {item.deadline}</span>
            )}
            <p className="text-xs text-muted ml-4">
              {item.evidence}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

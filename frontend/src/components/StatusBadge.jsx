const STATUS_LABELS = {
  loading: "Checking",
  connected: "Connected",
  degraded: "Degraded",
  error: "Offline",
};

export function StatusBadge({ status }) {
  const label = STATUS_LABELS[status] || "Unknown";
  return (
    <span className={`status-badge status-badge--${status}`} role="status">
      <span className="status-dot" aria-hidden="true" />
      {label}
    </span>
  );
}

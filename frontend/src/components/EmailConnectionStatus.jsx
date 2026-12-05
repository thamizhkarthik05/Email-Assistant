import { StatusBadge } from "./StatusBadge";

export function EmailConnectionStatus({ status, onDisconnect, testingImap, testingSmtp }) {
  const configured = status?.configured === true;
  const connected =
    configured && status.imap_connected === true && status.smtp_connected === true;

  const badgeStatus = connected
    ? "connected"
    : configured
    ? status.imap_connected === true || status.smtp_connected === true
      ? "degraded"
      : "degraded"
    : "error";

  return (
    <section className="card email-connection-status" aria-labelledby="email-connection-heading">
      <div className="card-header">
        <div>
          <h2 id="email-connection-heading" className="card-title">
            Email Account Connection
          </h2>
          <p className="card-subtitle">
            Configured provider:{status?.provider ? ` {status.provider}` : " none"}
          </p>
        </div>
        <div className="card-actions">
          <StatusBadge status={badgeStatus} />
          {configured && (
            <button
              type="button"
              className="btn-disconnect"
              onClick={onDisconnect}
              disabled={testingImap || testingSmtp}
            >
              Disconnect
            </button>
          )}
        </div>
      </div>

      {!configured && (
        <div className="state-box state-box--info">
          No email account configured. Use the form above to add one.
        </div>
      )}

      {configured && (
        <>
          <div className="metrics-grid">
            <div className="metric-item">
              <span className="metric-label">Email</span>
              <span className="metric-value">{status.email_address || "—"}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Provider</span>
              <span className="metric-value">{status.provider || "—"}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">IMAP</span>
              <span className="metric-value">
                {status.imap_connected ? "Connected" : "Not connected"}
              </span>
            </div>
            <div className="metric-item">
              <span className="metric-label">SMTP</span>
              <span className="metric-value">
                {status.smtp_connected ? "Connected" : "Not connected"}
              </span>
            </div>
          </div>

          {status.last_error && (
            <div className="state-box state-box--error" role="alert">
              <strong>Last error:</strong> {status.last_error}
            </div>
          )}
        </>
      )}
    </section>
  );
}

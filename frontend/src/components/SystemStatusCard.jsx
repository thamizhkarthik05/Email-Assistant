import { API_BASE_URL } from "../services/api";
import { StatusBadge } from "./StatusBadge";

export function SystemStatusCard({
  status,
  root,
  health,
  error,
  lastChecked,
  onRefresh,
}) {
  return (
    <section className="card" aria-labelledby="system-status-heading">
      <div className="card-header">
        <div>
          <h2 id="system-status-heading" className="card-title">
            System &amp; LLM Connectivity
          </h2>
          <p className="card-subtitle">
            Backend endpoint: <code>{API_BASE_URL}</code>
          </p>
        </div>
        <div className="card-actions">
          <StatusBadge status={status} />
          <button
            type="button"
            className="btn-secondary"
            onClick={onRefresh}
            disabled={status === "loading"}
          >
            {status === "loading" ? "Checking..." : "Refresh"}
          </button>
        </div>
      </div>

      {status === "loading" && (
        <div className="state-box state-box--info">
          Contacting MailMind AI backend and probing local Ollama service...
        </div>
      )}

      {status === "error" && (
        <div className="state-box state-box--error" role="alert">
          <strong>Backend Unavailable:</strong> {error}
          <p className="state-hint">
            Ensure FastAPI is running on <code>{API_BASE_URL}</code> with{" "}
            <code>uvicorn app.main:app --reload --port 8000</code>.
          </p>
        </div>
      )}

      {(status === "connected" || status === "degraded") && (
        <div className="metrics-grid">
          <div className="metric-item">
            <span className="metric-label">Application</span>
            <span className="metric-value">
              {root?.application || "MailMind AI"} ({root?.status || "Running"})
            </span>
          </div>
          <div className="metric-item">
            <span className="metric-label">Local LLM</span>
            <span className="metric-value">{health?.llm || "qwen2.5:3b"}</span>
          </div>
          <div className="metric-item">
            <span className="metric-label">Ollama Server</span>
            <span className="metric-value">
              {health?.llm_reachable ? "Reachable" : "Unreachable"}
            </span>
          </div>
          <div className="metric-item">
            <span className="metric-label">Model Ready</span>
            <span className="metric-value">
              {health?.llm_model_available ? "Available" : "Missing"}
            </span>
          </div>
        </div>
      )}

      {status === "degraded" && health?.llm_error && (
        <div className="state-box state-box--warning" role="alert">
          <strong>LLM Degraded:</strong> {health.llm_error}
        </div>
      )}

      {lastChecked && (
        <p className="card-footer">Last checked at {lastChecked}</p>
      )}
    </section>
  );
}

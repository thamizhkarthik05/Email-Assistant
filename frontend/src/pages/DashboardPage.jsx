import { SystemStatusCard } from "../components/SystemStatusCard";
import { EmailConnectionCard } from "../components/EmailConnectionCard";
import { useBackendStatus } from "../hooks/useBackendStatus";

export function DashboardPage() {
  const { status, root, health, error, lastChecked, refresh } =
    useBackendStatus();

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              M
            </span>
            <div>
              <h1 className="brand-title">MailMind AI</h1>
              <p className="brand-subtitle">
                Local Agentic Smart Email Assistant
              </p>
            </div>
          </div>
          <span className="phase-pill">Phase 1 Foundation</span>
        </div>
      </header>

      <main className="main-content">
        <SystemStatusCard
          status={status}
          root={root}
          health={health}
          error={error}
          lastChecked={lastChecked}
          onRefresh={refresh}
        />

        <EmailConnectionCard />

        <section className="card" aria-labelledby="architecture-heading">
          <h2 id="architecture-heading" className="card-title">
            Local Architecture Readiness
          </h2>
          <p className="card-subtitle">
            All inference runs 100% locally via Ollama with zero paid cloud APIs.
          </p>
          <div className="roadmap-grid">
            <div className="roadmap-item">
              <h3>FastAPI + Uvicorn</h3>
              <p>REST API gateway with CORS and live health diagnostics.</p>
            </div>
            <div className="roadmap-item">
              <h3>Ollama + Qwen 2.5:3B</h3>
              <p>Private, zero-cost local LLM inference via LangChain.</p>
            </div>
            <div className="roadmap-item">
              <h3>Upcoming Phases</h3>
              <p>
                IMAP ingestion, LangGraph triage, draft generation, and human
                approval workflows will appear here in Phase 2+.
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}

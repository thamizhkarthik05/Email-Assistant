import { SystemStatusCard } from "../components/SystemStatusCard";
import { EmailConnectionCard } from "../components/EmailConnectionCard";
import { EmailIntelligencePanel } from "../components/EmailIntelligencePanel";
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
          <span className="phase-pill">Phase 4 — AI Intelligence</span>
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

        <section className="card" aria-labelledby="ai-intelligence-heading">
          <h2 id="ai-intelligence-heading" className="card-title">
            AI Intelligence Demo
          </h2>
          <p className="card-subtitle">
            Sample AI analysis of an email using local qwen2.5:3b model.
          </p>
          <EmailIntelligencePanel emailId={1} />
        </section>

        <section className="card" aria-labelledby="architecture-heading">
          <h2 id="architecture-heading" className="card-title">
            Architecture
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
              <h3>Phase 4 — AI Intelligence</h3>
              <p>
                Classification, priority, summarization, intent extraction,
                action items, sentiment & tone analysis — all running locally.
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}

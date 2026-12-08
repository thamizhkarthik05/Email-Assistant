import { useState } from "react";
import { ClassificationBadge } from "./ClassificationBadge";
import { PriorityIndicator } from "./PriorityIndicator";
import { AISummarySection } from "./AISummarySection";
import { IntentDisplay } from "./IntentDisplay";
import { ActionItemsList } from "./ActionItemsList";
import { SentimentToneDisplay } from "./SentimentToneDisplay";
import { AnalyzeEmailAction } from "./AnalyzeEmailAction";

export function EmailIntelligencePanel({ emailId }) {
  const [analysisStatus, setAnalysisStatus] = useState("idle");
  const [data, setData] = useState(null);

  return (
    <section className="card" aria-labelledby="ai-intelligence-heading">
      <div className="card-header">
        <div>
          <h2 id="ai-intelligence-heading" className="card-title">
            AI Intelligence
          </h2>
          <p className="card-subtitle">
            Local AI analysis via Ollama (qwen2.5:3b)
          </p>
        </div>
        <div className="card-actions">
          <AnalyzeEmailAction
            emailId={emailId}
            status={analysisStatus}
            onAnalyze={setAnalysisStatus}
            onComplete={setData}
          />
        </div>
      </div>

      {analysisStatus === "loading" && (
        <div className="state-box state-box--info">
          Analyzing email... Please wait.
        </div>
      )}

      {analysisStatus === "error" && (
        <div className="state-box state-box--error" role="alert">
          Analysis failed. Please try again.
        </div>
      )}

      {data && (
        <>
          <ClassificationBadge
            category={data.results.classification?.category}
            confidence={data.results.classification?.confidence}
          />
          <PriorityIndicator
            level={data.results.priority?.level}
            confidence={data.results.priority?.confidence}
          />
          <AISummarySection data={data.results.summary} />
          <IntentDisplay intents={data.results.intent} />
          <ActionItemsList items={data.results.actions?.items} />
          <SentimentToneDisplay
            sentiment={data.results.sentiment}
            tone={data.results.sentiment}
          />
        </>
      )}

      {!data && analysisStatus !== "loading" && analysisStatus !== "error" && (
        <div className="state-box state-box--info">
          No AI analysis available for this email. Click "Analyze" to run
          local AI processing.
        </div>
      )}
    </section>
  );
}

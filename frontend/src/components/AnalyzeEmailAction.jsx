import { useState } from "react";
import { analyzeEmail } from "../services/api";

export function AnalyzeEmailAction({ emailId, status, onAnalyze, onComplete }) {
  const [analyzing, setAnalyzing] = useState(status === "loading");

  const handleAnalyze = async () => {
    setAnalyzing(true);
    onAnalyze("loading");
    try {
      const result = await analyzeEmail(emailId);
      setAnalysisStatus(result.status);
      setData(result);
      onComplete && onComplete(result);
    } catch (err) {
      setAnalysisStatus("error");
      console.error("Analysis failed:", err);
    } finally {
      setAnalyzing(false);
    }
  };

  let analysisStatus = status;
  let data = null;
  const setAnalysisStatus = (s) => {
    analysisStatus = s;
  };
  const setData = (d) => {
    data = d;
  };

  return (
    <button
      type="button"
      className="btn-submit"
      disabled={analyzing || analysisStatus === "loading"}
      onClick={handleAnalyze}
    >
      {analyzing ? (
        <>
          <span className="spinner" aria-hidden="true" />
          Analyzing…
        </>
      ) : analysisStatus === "complete" ? (
        "Analyzed"
      ) : analysisStatus === "partial" ? (
        "Partially Analyzed"
      ) : analysisStatus === "failed" ? (
        "Analysis Failed"
      ) : (
        "Analyze Email"
      )}
    </button>
  );
}

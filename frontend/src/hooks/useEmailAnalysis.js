import { useCallback, useEffect, useState } from "react";
import {
  analyzeEmail,
  analyzeBatch,
  getEmailIntelligence,
  getEmailActionItems,
  reanalyzeEmail,
  getJobStatus,
  getAIStatus,
} from "../services/api";

/**
 * Custom hook for AI analysis state management.
 */
export function useEmailAnalysis() {
  const [status, setStatus] = useState("idle");
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const analyzeEmailById = useCallback(async (emailId, capabilities = []) => {
    setAnalyzing(true);
    setError(null);
    try {
      const result = await analyzeEmail(emailId, capabilities);
      setData(result);
      setStatus(result.status || "complete");
      return result;
    } catch (err) {
      setError(err.message || "Analysis failed.");
      setStatus("error");
      throw err;
    } finally {
      setAnalyzing(false);
    }
  }, []);

  const reanalyzeEmailById = useCallback(async (emailId, capabilities = []) => {
    setAnalyzing(true);
    setError(null);
    try {
      const result = await reanalyzeEmail(emailId, capabilities);
      setData(result);
      setStatus(result.status || "complete");
      return result;
    } catch (err) {
      setError(err.message || "Reanalysis failed.");
      setStatus("error");
      throw err;
    } finally {
      setAnalyzing(false);
    }
  }, []);

  const loadIntelligence = useCallback(async (emailId) => {
    setAnalyzing(true);
    setError(null);
    try {
      const result = await getEmailIntelligence(emailId);
      setData(result);
      setStatus("complete");
      return result;
    } catch (err) {
      setError(err.message || "Unable to load intelligence.");
      setStatus("error");
    } finally {
      setAnalyzing(false);
    }
  }, []);

  const loadActionItems = useCallback(async (emailId) => {
    setAnalyzing(true);
    setError(null);
    try {
      const result = await getEmailActionItems(emailId);
      setData(result);
      setStatus("complete");
      return result;
    } catch (err) {
      setError(err.message || "Unable to load action items.");
      setStatus("error");
    } finally {
      setAnalyzing(false);
    }
  }, []);

  return {
    status,
    data,
    error,
    analyzing,
    analyzeEmail: analyzeEmailById,
    reanalyzeEmail: reanalyzeEmailById,
    loadIntelligence,
    loadActionItems,
  };
}

import { useCallback, useEffect, useState } from "react";
import { fetchHealthStatus, fetchRootStatus } from "../services/api";

/**
 * Custom hook that polls or refreshes FastAPI root and health status.
 */
export function useBackendStatus() {
  const [state, setState] = useState({
    status: "loading", // "loading" | "connected" | "degraded" | "error"
    root: null,
    health: null,
    error: null,
    lastChecked: null,
  });

  const refresh = useCallback(async () => {
    setState((prev) => ({
      ...prev,
      status: "loading",
      error: null,
    }));

    try {
      const [root, health] = await Promise.all([
        fetchRootStatus(),
        fetchHealthStatus(),
      ]);

      const nextStatus = health?.status === "healthy" ? "connected" : "degraded";
      setState({
        status: nextStatus,
        root,
        health,
        error: null,
        lastChecked: new Date().toLocaleTimeString(),
      });
    } catch (err) {
      setState({
        status: "error",
        root: null,
        health: null,
        error: err.message || "Unable to reach MailMind AI backend.",
        lastChecked: new Date().toLocaleTimeString(),
      });
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { ...state, refresh };
}

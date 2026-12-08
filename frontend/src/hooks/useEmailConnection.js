import { useCallback, useEffect, useState } from "react";
import {
  configureAccount,
  disconnectAccount,
  fetchEmailStatus,
  fetchFolders,
  fetchInbox,
  fetchProviders,
  testImap,
  testSmtp,
} from "../services/api";

/**
 * Custom hook managing email-account configuration and connectivity state.
 */
export function useEmailConnection() {
  const [providers, setProviders] = useState([]);
  const [status, setStatus] = useState(null);
  const [folders, setFolders] = useState([]);
  const [inbox, setInbox] = useState([]);
  const [error, setError] = useState(null);
  const [configuring, setConfiguring] = useState(false);
  const [testingImap, setTestingImap] = useState(false);
  const [testingSmtp, setTestingSmtp] = useState(false);

  const setLoadingError = useCallback((err) => {
    setError(err);
    setConfiguring(false);
    setTestingImap(false);
    setTestingSmtp(false);
  }, []);

  const loadProviders = useCallback(async () => {
    try {
      const data = await fetchProviders();
      setProviders(data);
    } catch (err) {
      setError(err.message || "Unable to load email providers.");
    }
  }, []);

  const loadStatus = useCallback(async () => {
    try {
      const data = await fetchEmailStatus();
      setStatus(data);
      setError(null);
    } catch (err) {
      setError(err.message || "Unable to load email connection status.");
    }
  }, []);

  const configureAccountAction = useCallback(
    async (account) => {
      setConfiguring(true);
      setError(null);
      try {
        const result = await configureAccount(account);
        // Fetch the actual backend state to ensure React state reflects
        // the real backend singleton, not just the configure response.
        // This fixes the dashboard/API synchronization discrepancy.
        try {
          const statusResult = await fetchEmailStatus();
          setStatus(statusResult);
        } catch (statusErr) {
          // If status fetch fails, fall back to configure response state.
          setStatus((prev) => ({
            ...prev,
            configured: true,
            email_address: result.email_address,
            provider: result.provider,
            imap_configured: result.imap_configured,
            smtp_configured: result.smtp_configured,
          }));
        }
        return result;
      } catch (err) {
        setLoadingError(err);
        throw err;
      } finally {
        setConfiguring(false);
      }
    },
    [setLoadingError, fetchEmailStatus]
  );

  const testImapAction = useCallback(async () => {
    setTestingImap(true);
    setError(null);
    try {
      const result = await testImap();
      setStatus((prev) => ({ ...prev, imap_connected: true, last_error: null }));
      return result;
    } catch (err) {
      setStatus((prev) => ({ ...prev, imap_connected: false, last_error: err.message }));
      setLoadingError(err);
      throw err;
    } finally {
      setTestingImap(false);
    }
  }, [setLoadingError]);

  const testSmtpAction = useCallback(async () => {
    setTestingSmtp(true);
    setError(null);
    try {
      const result = await testSmtp();
      setStatus((prev) => ({ ...prev, smtp_connected: true, last_error: null }));
      return result;
    } catch (err) {
      setStatus((prev) => ({ ...prev, smtp_connected: false, last_error: err.message }));
      setLoadingError(err);
      throw err;
    } finally {
      setTestingSmtp(false);
    }
  }, [setLoadingError]);

  const loadFoldersAction = useCallback(async () => {
    try {
      const data = await fetchFolders();
      setFolders(data);
    } catch (err) {
      setError(err.message || "Unable to load mailbox folders.");
    }
  }, []);

  const loadInboxAction = useCallback(
    async (limit = 10) => {
      try {
        const data = await fetchInbox(limit);
        setInbox(data.messages || []);
      } catch (err) {
        setError(err.message || "Unable to load inbox metadata.");
      }
    },
    []
  );

  const disconnectAction = useCallback(async () => {
    try {
      await disconnectAccount();
      setStatus(null);
      setFolders([]);
      setInbox([]);
      setError(null);
    } catch (err) {
      setError(err.message || "Unable to disconnect.");
      throw err;
    }
  }, []);

  useEffect(() => {
    loadProviders();
    loadStatus();
  }, [loadProviders, loadStatus]);

  return {
    providers,
    status,
    folders,
    inbox,
    error,
    configuring,
    testingImap,
    testingSmtp,
    loadProviders,
    loadStatus,
    configureAccount: configureAccountAction,
    testImap: testImapAction,
    testSmtp: testSmtpAction,
    loadFolders: loadFoldersAction,
    loadInbox: loadInboxAction,
    disconnect: disconnectAction,
  };
}

import { useState } from "react";
import { EmailProviderSelector } from "./EmailProviderSelector";
import { EmailConfigurationForm } from "./EmailConfigurationForm";
import { EmailConnectionStatus } from "./EmailConnectionStatus";
import { ConnectionTestButton } from "./ConnectionTestButton";
import { useEmailConnection } from "../hooks/useEmailConnection";

export function EmailConnectionCard() {
  const {
    providers,
    status,
    configuring,
    testingImap,
    testingSmtp,
    error,
    configureAccount: configureAccountAction,
    testImap,
    testSmtp,
    disconnect,
  } = useEmailConnection();

  const [provider, setProvider] = useState("");
  const [configured, setConfigured] = useState(!!status?.configured);

  const handleConfigured = () => {
    setConfigured(true);
  };

  return (
    <section className="card email-connection-card" aria-labelledby="email-connection-card-heading">
      <div className="card-header">
        <div>
          <h2 id="email-connection-card-heading" className="card-title">
            Connect an email account
          </h2>
          <p className="card-subtitle">
            Configure IMAP/SMTP access and verify connectivity. No email is
            sent and no password is stored in the browser.
          </p>
        </div>
      </div>

      {configured && status && (
        <EmailConnectionStatus
          status={status}
          onDisconnect={disconnect}
          testingImap={testingImap}
          testingSmtp={testingSmtp}
        />
      )}

      {!configured && (
        <>
          <div className="form-section">
            <EmailProviderSelector
              value={provider}
              onChange={setProvider}
              providers={providers}
              disabled={configuring}
            />
          </div>

          <EmailConfigurationForm
            providers={providers}
            provider={provider}
            setProvider={setProvider}
            configuring={configuring}
            onConfigured={handleConfigured}
          />

          {error && (
            <div className="form-alert form-alert--error" role="alert">
              {error}
            </div>
          )}
        </>
      )}

      {configured && status && status.configured && (
        <div className="test-actions">
          <ConnectionTestButton
            kind="imap"
            onTest={testImap}
            testing={testingImap}
          />
          <ConnectionTestButton
            kind="smtp"
            onTest={testSmtp}
            testing={testingSmtp}
          />
        </div>
      )}
    </section>
  );
}

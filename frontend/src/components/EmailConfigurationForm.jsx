import { useState } from "react";
import { configureAccount } from "../services/api";

const SECURITY_MODES = ["SSL", "STARTTLS"];

export function EmailConfigurationForm({
  providers,
  provider,
  setProvider,
  configuring,
  onConfigured,
}) {
  const [form, setForm] = useState({
    email_address: "",
    imap_host: "",
    imap_port: "",
    imap_security: "SSL",
    smtp_host: "",
    smtp_port: "",
    smtp_security: "SSL",
    username: "",
    password: "",
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState(null);

  const handleChange = (key) => (e) => {
    setForm((prev) => ({ ...prev, [key]: e.target.value }));
    if (fieldErrors[key]) setFieldErrors((prev) => ({ ...prev, [key]: null }));
  };

  const handleSecurityChange = (key) => (value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const validate = () => {
    const errors = {};
    const emailRe = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
    if (!form.email_address || !emailRe.test(form.email_address)) {
      errors.email_address = "Enter a valid email address.";
    }
    if (provider === "custom") {
      if (!form.imap_host) errors.imap_host = "IMAP host is required for custom providers.";
      if (!form.smtp_host) errors.smtp_host = "SMTP host is required for custom providers.";
    }
    if (!form.password) errors.password = "Password or app password is required.";
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError(null);
    if (!validate()) return;

    try {
      const payload = {
        provider,
        email_address: form.email_address.trim().toLowerCase(),
        password: form.password,
        ...(provider === "custom"
          ? {
              imap_host: form.imap_host.trim(),
              imap_port: form.imap_port || undefined,
              imap_security: form.imap_security,
              smtp_host: form.smtp_host.trim(),
              smtp_port: form.smtp_port || undefined,
              smtp_security: form.smtp_security,
            }
          : {}),
        ...(form.username ? { username: form.username.trim() } : {}),
      };
      await configureAccount(payload);
      setSubmitError(null);
      if (onConfigured) onConfigured(payload);
    } catch (err) {
      setSubmitError(
        err.body && err.body.message ? err.body.message : err.message || "Configuration failed."
      );
    }
  };

  const isCustom = provider === "custom";

  return (
    <form className="email-config-form" onSubmit={handleSubmit} noValidate>
      <div className="form-grid">
        <div className="form-field">
          <label>Email address</label>
          <input
            type="email"
            name="email_address"
            value={form.email_address}
            onChange={handleChange("email_address")}
            placeholder="you@example.com"
            disabled={configuring}
            aria-invalid={!!fieldErrors.email_address}
          />
          {fieldErrors.email_address && (
            <span className="form-error">{fieldErrors.email_address}</span>
          )}
        </div>

        <div className="form-field">
          <label>Provider</label>
          <select
            value={provider || ""}
            onChange={(e) => setProvider(e.target.value)}
            disabled={configuring || !providers.length}
          >
            <option value="" disabled>
              Select a provider
            </option>
            {providers.map((p) => (
              <option key={p.name} value={p.name}>
                {p.display_name}
              </option>
            ))}
          </select>
        </div>

        {isCustom && (
          <>
            <div className="form-field">
              <label>IMAP host</label>
              <input
                type="text"
                name="imap_host"
                value={form.imap_host}
                onChange={handleChange("imap_host")}
                placeholder="imap.example.com"
                disabled={configuring}
                aria-invalid={!!fieldErrors.imap_host}
              />
              {fieldErrors.imap_host && <span className="form-error">{fieldErrors.imap_host}</span>}
            </div>
            <div className="form-field">
              <label>IMAP port</label>
              <input
                type="number"
                name="imap_port"
                value={form.imap_port}
                onChange={handleChange("imap_port")}
                placeholder="993"
                disabled={configuring}
              />
            </div>
            <div className="form-field">
              <label>IMAP security</label>
              <select
                value={form.imap_security}
                onChange={handleSecurityChange("imap_security")}
                disabled={configuring}
              >
                {SECURITY_MODES.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>SMTP host</label>
              <input
                type="text"
                name="smtp_host"
                value={form.smtp_host}
                onChange={handleChange("smtp_host")}
                placeholder="smtp.example.com"
                disabled={configuring}
                aria-invalid={!!fieldErrors.smtp_host}
              />
              {fieldErrors.smtp_host && <span className="form-error">{fieldErrors.smtp_host}</span>}
            </div>
            <div className="form-field">
              <label>SMTP port</label>
              <input
                type="number"
                name="smtp_port"
                value={form.smtp_port}
                onChange={handleChange("smtp_port")}
                placeholder="465"
                disabled={configuring}
              />
            </div>
            <div className="form-field">
              <label>SMTP security</label>
              <select
                value={form.smtp_security}
                onChange={handleSecurityChange("smtp_security")}
                disabled={configuring}
              >
                {SECURITY_MODES.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>Username</label>
              <input
                type="text"
                name="username"
                value={form.username}
                onChange={handleChange("username")}
                placeholder="Defaults to email address"
                disabled={configuring}
              />
            </div>
          </>
        )}

        <div className="form-field">
          <label>Password / App password</label>
          <input
            type="password"
            name="password"
            value={form.password}
            onChange={handleChange("password")}
            placeholder="••••••••"
            disabled={configuring}
            aria-invalid={!!fieldErrors.password}
            autoComplete="current-password"
          />
          {fieldErrors.password && <span className="form-error">{fieldErrors.password}</span>}
          <span className="form-hint">
            Held in backend memory only; never stored in the browser.
          </span>
        </div>
      </div>

      {submitError && (
        <div className="form-alert form-alert--error" role="alert">
          {submitError}
        </div>
      )}

      <button
        type="submit"
        className="btn-submit"
        disabled={configuring || !provider || !form.email_address || !form.password}
      >
        {configuring ? "Configuring…" : "Configure account"}
      </button>
    </form>
  );
}

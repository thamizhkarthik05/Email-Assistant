export function ConnectionTestButton({ kind, onTest, testing, label }) {
  const isImap = kind === "imap";
  return (
    <button
      type="button"
      className={`conn-test-btn conn-test-btn--${kind}`}
      disabled={testing}
      onClick={onTest}
      aria-label={label || (`Test ${kind.toUpperCase()} connection`)}
    >
      {testing ? (
        <>
          <span className="spinner" aria-hidden="true"></span>
          {label || (isImap ? "Testing IMAP…" : "Testing SMTP…")}
        </>
      ) : (
        label || (isImap ? "Test IMAP" : "Test SMTP")
      )}
    </button>
  );
}

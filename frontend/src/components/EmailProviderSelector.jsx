import { useState } from "react";

export function EmailProviderSelector({ value, onChange, providers, disabled }) {
  const [opened, setOpened] = useState(false);

  const handleSelect = (name) => {
    setOpened(false);
    onChange(name);
  };

  return (
    <div className="email-provider-selector" role="combobox" aria-expanded={opened}>
      <button
        type="button"
        className="provider-picker"
        disabled={disabled}
        onClick={() => setOpened((o) => !o)}
        aria-label="Select email provider"
      >
        <span className="provider-label">
          {providers.find((p) => p.name === value)?.display_name || value || "Select provider"}
        </span>
        <span className="provider-arrow" aria-hidden="true">
          {opened ? "▲" : "▼"}
        </span>
      </button>

      {opened && (
        <div className="provider-list" role="listbox">
          {providers.map((p) => (
            <button
              key={p.name}
              type="button"
              className={`provider-option${value === p.name ? " provider-option--selected" : ""}`}
              onClick={() => handleSelect(p.name)}
              role="option"
              aria-selected={value === p.name}
            >
              <span className="provider-option-name">{p.display_name}</span>
              {p.requires_app_password && (
                <span className="provider-badge" title="App password typically required">
                  App password
                </span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

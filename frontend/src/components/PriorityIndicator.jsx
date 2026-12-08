export function PriorityIndicator({ level, confidence }) {
  const levelStyles = {
    critical: "bg-red-100 text-red-800",
    high: "bg-orange-100 text-orange-800",
    medium: "bg-yellow-100 text-yellow-800",
    low: "bg-green-100 text-green-800",
    unknown: "bg-gray-100 text-gray-800",
  };

  const confidencePercent = Math.round((confidence || 0) * 100);

  return (
    <div className="flex items-center gap-2">
      <span
        className={`text-xs font-medium px-2 py-1 rounded ${levelStyles[level] || "bg-gray-100 text-gray-800"}`}
      >
        {level?.charAt(0).toUpperCase() + level?.slice(1) || "—"}
      </span>
      <span className="text-xs text-muted">Confidence: {confidencePercent}%</span>
    </div>
  );
}

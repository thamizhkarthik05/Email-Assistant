export function ClassificationBadge({ category, confidence }) {
  const categoryStyles = {
    primary: "bg-blue-100 text-blue-800",
    social: "bg-purple-100 text-purple-800",
    promotions: "bg-orange-100 text-orange-800",
    updates: "bg-green-100 text-green-800",
    forums: "bg-indigo-100 text-indigo-800",
    "spam-like": "bg-red-100 text-red-800",
    unknown: "bg-gray-100 text-gray-800",
  };

  const confidencePercent = Math.round((confidence || 0) * 100);

  return (
    <div className="flex items-center gap-2">
      <span
        className={`text-xs font-medium px-2 py-1 rounded ${categoryStyles[category] || "bg-gray-100 text-gray-800"}`}
      >
        {category?.charAt(0).toUpperCase() + category?.slice(1) || "—"}
      </span>
      <span className="text-xs text-muted">Confidence: {confidencePercent}%</span>
    </div>
  );
}

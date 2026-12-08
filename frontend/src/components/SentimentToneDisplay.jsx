export function SentimentToneDisplay({ sentiment, tone }) {
  if (!sentiment) return null;

  return (
    <section className="card" aria-labelledby="sentiment-heading">
      <h2 id="sentiment-heading" className="card-title">
        Sentiment & Tone
      </h2>
      <div className="flex gap-4">
        <span className="text-xs font-medium px-2 py-1 rounded bg-blue-100 text-blue-800">
          Sentiment: {sentiment.sentiment?.charAt(0).toUpperCase() + sentiment.sentiment?.slice(1)}
        </span>
        <span className="text-xs font-medium px-2 py-1 rounded bg-green-100 text-green-800">
          Tone: {sentiment.tone?.charAt(0).toUpperCase() + sentiment.tone?.slice(1)}
        </span>
      </div>
      <p className="text-xs text-muted">
        Confidence: Sentiment {Math.round((sentiment.sentiment_confidence || 0) * 100)}%, Tone {Math.round((sentiment.tone_confidence || 0) * 100)}%
      </p>
      <p className="text-xs text-muted">
        Evidence: "{sentiment.sentiment_evidence}" / "{sentiment.tone_evidence}"
      </p>
    </section>
  );
}

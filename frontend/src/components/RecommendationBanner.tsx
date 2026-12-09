import type { Recommendation } from "../types";

export function RecommendationBanner({ recommendation }: { recommendation: Recommendation }) {
  return (
    <section className="banner" aria-live="polite">
      <div className="banner-title">Recommended: {recommendation.route_name}</div>
      <p>{recommendation.reason}</p>
      {recommendation.advisories.map((advisory) => (
        <p key={advisory} className="advisory">
          {advisory}
        </p>
      ))}
    </section>
  );
}
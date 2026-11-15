import { landingConfig as config } from "../../landing/config";
import { Section, SectionHeading } from "./chrome";

export function Explainer() {
  const explainer = config.explainer;
  return (
    <Section id="explainer">
      <SectionHeading eyebrow={explainer.eyebrow} title={explainer.title} text={explainer.text} />
      <figure className="mt-10 overflow-hidden rounded-2xl border border-line bg-card shadow-card">
        <video
          className="aspect-video w-full bg-page"
          controls
          playsInline
          preload="metadata"
          poster="/rota-explainer-poster.jpg"
          aria-label={explainer.title}
        >
          <source src="/rota-explainer.mp4" type="video/mp4" />
        </video>
      </figure>
    </Section>
  );
}

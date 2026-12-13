import React, { useEffect, useState } from "react";
import AppLink from "./AppLink.jsx";
import Icon from "./Icon.jsx";

function SampleGallery({ records, status, t }) {
  const [selectedId, setSelectedId] = useState("");
  const selected = records.find(({ id }) => id === selectedId) || records[0];

  return (
    <section className="us-section" id="examples" aria-labelledby="example-title">
      <div className="us-section-heading">
        <h2 id="example-title">{t("examplesTitle", "From photo to finding")}</h2>
        <p>{t("examplesDescription", "Compare each original photo with the areas highlighted for review.")}</p>
      </div>
      {status === "loading" && (
        <div className="us-gallery-skeleton" role="status" aria-busy="true">
          <span className="us-sr-only">{t("loadingExamples", "Loading example photos…")}</span>
        </div>
      )}
      {status === "unavailable" && (
        <p role="status">{t("unavailableExamples", "Example photos are unavailable right now.")}</p>
      )}
      {selected && (
        <div className="us-gallery">
          <div className="us-example-options" role="group" aria-label={t("photoExamples", "Photo examples")}>
            {records.map(({ id, label }) => (
              <button key={id} type="button" aria-pressed={selected.id === id} onClick={() => setSelectedId(id)}>
                {label}
              </button>
            ))}
          </div>
          <figure className="us-comparison">
            <div className="us-comparison-grid">
              <div>
                <span>{t("original", "Original photo")}</span>
                <img src={selected.original} alt={selected.label} loading="lazy" />
              </div>
              <div>
                <span>{t("overlay", "Highlighted areas")}</span>
                <img src={selected.overlay} alt={selected.description || selected.label} loading="lazy" />
              </div>
            </div>
            <figcaption>
              {selected.description && <p>{selected.description}</p>}
              {Array.isArray(selected.legend) && selected.legend.length > 0 && (
                <ul className="us-sample-legend">
                  {selected.legend.map(({ label, color }) => (
                    <li key={label}>
                      <span aria-hidden="true" style={{ backgroundColor: color }} />
                      {label}
                    </li>
                  ))}
                </ul>
              )}
              {selected.attribution && <small>{selected.attribution}</small>}
            </figcaption>
          </figure>
        </div>
      )}
    </section>
  );
}

export default function HomePage({ user, navigate, t }) {
  const [gallery, setGallery] = useState({ records: [], status: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    fetch(`${import.meta.env.BASE_URL}samples/manifest.json`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("Could not load sample photos.");
        return response.json();
      })
      .then(({ samples }) => {
        if (!Array.isArray(samples) || !samples.length) throw new Error("No sample photos are available.");
        if (!controller.signal.aborted) setGallery({ records: samples, status: "ready" });
      })
      .catch(() => {
        if (!controller.signal.aborted) setGallery({ records: [], status: "unavailable" });
      });
    return () => controller.abort();
  }, []);

  const gettingStarted = user ? "/projects" : "/register";
  const startLabel = user ? t("projects", "My projects") : t("register", "Create an account");
  const steps = [
    ["camera", t("uploadTitle", "Capture the area"), t("uploadDescription", "Choose one area and add photos in the order you took them.")],
    ["scan", t("findTitle", "Identify visible deterioration"), t("findDescription", "See highlighted areas on your photos with a plain-language explanation.")],
    ["clipboard", t("prioritizeTitle", "Prioritize maintenance"), t("prioritizeDescription", "Review an ordered priority list and keep a history of your inspections.")],
  ];
  const audiences = [
    ["building", t("audienceEngineer", "Engineers and maintenance teams"), t("audienceEngineerDetail", "Prepare for a site visit and group photos by inspection area.")],
    ["shop", t("audienceBusiness", "Shop and market owners"), t("audienceBusinessDetail", "Identify areas to check in your shop, market, or building.")],
    ["house", t("audienceHome", "Homeowners"), t("audienceHomeDetail", "Keep track of visible changes in your home over time.")],
  ];

  return (
    <div className="us-container us-home">
      <section className="us-hero" aria-labelledby="home-title">
        <div className="us-hero-copy">
          <h1 id="home-title">{t("heroTitle", "Understand damage. Prioritize repairs.")}</h1>
          <p>{t("heroDescription", "Inspect buildings and infrastructure through photographs. Identify visible deterioration and decide where to plan maintenance first.")}</p>
          <div className="us-actions">
            <AppLink to={gettingStarted} navigate={navigate} className="us-button us-button-primary">{startLabel}<Icon name="arrow" size={16} /></AppLink>
            <a className="us-button us-button-secondary" href="#examples">{t("viewExamples", "View examples")}</a>
          </div>
        </div>
        <figure className="us-hero-image">
          <img src={`${import.meta.env.BASE_URL}concrete-deterioration.jpeg`} alt={t("concretePhotoAlt", "Close-up of a deep crack in a concrete surface")} width="1030" height="575" />
          <figcaption>{t("concretePhotoCaption", "Concrete deterioration · Reference photograph")}</figcaption>
        </figure>
      </section>

      <SampleGallery records={gallery.records} status={gallery.status} t={t} />

      <section className="us-section" aria-labelledby="how-title">
        <div className="us-section-heading"><h2 id="how-title">{t("howItWorks", "How it works")}</h2></div>
        <ol className="us-feature-grid">
          {steps.map(([icon, title, description], index) => (
            <li className="us-feature-card" key={title}>
              <span className="us-step-number" aria-hidden="true">{String(index + 1).padStart(2, "0")}</span>
              <Icon name={icon} size={20} className="us-feature-icon" />
              <h3>{title}</h3><p>{description}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="us-section us-guide" aria-labelledby="guide-title">
        <div>
          <h2 id="guide-title">{t("guideTitle", "Take photos we can use")}</h2>
          <ul>
            <li>{t("guideDaylight", "Use daylight and avoid deep shadows.")}</li>
            <li>{t("guideDistance", "Stand about 1–2 metres away when it is safe to do so.")}</li>
            <li>{t("guideOrder", "Photograph one area per sequence and keep the photos in order.")}</li>
          </ul>
        </div>
        <div>
          <h2>{t("colorsTitle", "Read the colours and priorities")}</h2>
          <p>{t("colorsHelp", "Colours on a photo mark different types of possible damage. Repair priorities are shown separately in words.")}</p>
          <ul className="us-priority-key">
            <li className="us-urgent"><Icon name="alert" size={14} />{t("urgent", "Urgent")}</li>
            <li className="us-planned"><Icon name="clock" size={14} />{t("planned", "Planned")}</li>
            <li className="us-monitor"><Icon name="eye" size={14} />{t("monitor", "Monitor")}</li>
          </ul>
        </div>
      </section>

      <section className="us-section" aria-labelledby="audience-title">
        <div className="us-section-heading"><h2 id="audience-title">{t("audienceTitle", "For the places you look after")}</h2></div>
        <ul className="us-feature-grid us-audience-grid">
          {audiences.map(([icon, title, description]) => (
            <li className="us-feature-card" key={title}>
              <Icon name={icon} size={20} className="us-feature-icon" />
              <h3>{title}</h3><p>{description}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="us-section us-limits" aria-labelledby="limits-title">
        <div>
          <h2 id="limits-title">{t("limitsTitle", "Keep an engineer in the loop")}</h2>
          <p>{t("limits", "This tool screens for visible damage in your photos. Use a qualified engineering inspection for decisions about structural safety.")}</p>
        </div>
        <AppLink to={gettingStarted} navigate={navigate} className="us-button us-button-primary">{startLabel}<Icon name="arrow" size={16} /></AppLink>
      </section>
    </div>
  );
}

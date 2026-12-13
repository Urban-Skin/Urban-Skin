import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import PageLink from "./AppLink.jsx";
import Icon from "./Icon.jsx";
import "./projects.css";

const PROJECT_TYPES = {
  house: ["Home", "house"],
  shop: ["Shop", "shop"],
  market: ["Market", "shop"],
  building: ["Building", "building"],
  bridge: ["Bridge", "bridge"],
  road: ["Road", "road"],
  other: ["Other area", "other"],
};

const INSPECTION_TYPES = {
  walls: "Walls and interior surfaces",
  dacl10k: "Bridges, roads, and outdoor structures",
  corrosion: "Steel and rust",
  floodnet: "Flooding and standing water",
  facade: "Building exterior overview",
};

const INSPECTION_PHOTO_GUIDANCE = {
  walls: "Fill the frame with the affected wall surface. Take a separate close-up of each crack, mould patch, peeling area, or water stain. Keep furniture and other background objects outside the close-up.",
  dacl10k: "Fill the frame with the concrete defect, such as a crack, chipped concrete, or exposed steel bars. Add a close-up from a second angle if the defect is hard to see.",
  corrosion: "Photograph the steel surface up close so rust or pitting is visible.",
  floodnet: "Use an aerial view showing streets or buildings affected by flooding.",
  facade: "Use a clear photo of the building exterior to mark visible features. A condition score is unavailable for this inspection type.",
};

const PRIORITIES = {
  urgent: { label: "Urgent", order: 0, action: "Arrange a priority visit with a qualified inspector." },
  planned: { label: "Planned", order: 1, action: "Record the location and plan a closer inspection." },
  monitor: { label: "Monitor", order: 2, action: "Save this photo and recheck the same area at your next inspection." },
};

const PHOTO_FORMATS = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp" };
const MAX_PHOTOS = 40;

function projectPath(projectId) {
  return `/projects/${encodeURIComponent(projectId)}`;
}

function reviewPath(projectId, inspectionId) {
  return `${projectPath(projectId)}/inspections/${encodeURIComponent(inspectionId)}`;
}

function inspectPath(projectId, dataset) {
  const path = `/inspect/${encodeURIComponent(projectId)}`;
  return dataset ? `${path}?type=${encodeURIComponent(dataset)}` : path;
}

function formatDate(value, locale) {
  // SQLite returns UTC timestamps without an explicit offset.
  const timestamp = value.endsWith("Z") || /[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`;
  return new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(timestamp));
}

function formatValue(value, locale) {
  return new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(value);
}

function usePageData(load) {
  const [revision, setRevision] = useState(0);
  const [request, setRequest] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setRequest({ load, revision, data });
      },
      (error) => {
        if (!controller.signal.aborted) setRequest({ load, revision, error });
      },
    );
    return () => controller.abort();
  }, [load, revision]);

  const current = request?.load === load && request.revision === revision ? request : null;
  return { ...current, loading: !current, retry: () => setRevision((value) => value + 1) };
}

function PageStatus({ request, back, navigate }) {
  if (request.loading) {
    return (
      <div className="project-skeleton" role="status" aria-label="Loading this page">
        <div /><div /><div />
      </div>
    );
  }
  return (
    <section className="project-card project-empty" role="alert">
      <h2>We couldn’t open this page</h2>
      <p>{request.error.message || "Check your connection and try again."}</p>
      <div className="project-actions">
        <button type="button" className="project-button" onClick={request.retry}>Try again</button>
        {back && <PageLink className="project-button project-button-neutral" to={back} navigate={navigate}>Back to projects</PageLink>}
      </div>
    </section>
  );
}

function Priority({ priority, uncertain = false, emptyLabel = "Priority unavailable" }) {
  const label = uncertain ? "Needs review" : PRIORITIES[priority]?.label ?? emptyLabel;
  const kind = uncertain ? "uncertain" : priority || "unknown";
  const icon = kind === "urgent" || kind === "uncertain" ? "alert" : kind === "planned" ? "clock" : "eye";
  return <span className={`project-priority project-priority-${kind}`}><Icon name={icon} size={14} />{label}</span>;
}

function InspectionPriority({ inspection, historyAvailable = true }) {
  if (!inspection) return <Priority emptyLabel={historyAvailable ? "No priority yet" : "Priority unavailable"} />;
  const { overall_priority: priority, uncertain_photo_count: uncertainCount } = inspection;
  const needsReview = uncertainCount > 0;
  if (needsReview && priority) {
    return <span className="project-priority-group"><Priority priority={priority} /><Priority uncertain /></span>;
  }
  return <Priority priority={priority} uncertain={needsReview} />;
}

function ConditionSummary({ inspection, locale }) {
  const { overall_score: score, scored_photo_count: scoredCount, photo_count: photoCount } = inspection;
  const hasScore = Number.isFinite(score);
  const fill = hasScore ? Math.max(0, Math.min(100, score)) : 0;
  const needsReview = inspection.uncertain_photo_count > 0;
  const guidance = PRIORITIES[inspection.overall_priority]?.action;
  const unavailable = inspection.dataset === "facade" ? "Unavailable for this inspection type" : "Unavailable";
  return (
    <dl className="project-condition">
      <div className="project-card">
        <dt>Condition score</dt>
        <dd>{hasScore ? <><strong>{formatValue(score, locale)}</strong><span> / 100</span></> : unavailable}</dd>
        {(hasScore || needsReview) && (
          <dd className="project-condition-guidance">
            {formatValue(scoredCount, locale)} of {formatValue(photoCount, locale)} {photoCount === 1 ? "photo" : "photos"} scored.
            {needsReview && " An inspection score requires a result for every photo."}
          </dd>
        )}
        {hasScore && <span className="project-finding-track" aria-hidden="true"><span style={{ width: `${fill}%` }} /></span>}
      </div>
      <div className="project-card">
        <dt>Maintenance priority</dt>
        <dd><InspectionPriority inspection={inspection} /></dd>
        {guidance && <dd className="project-condition-guidance">{guidance}</dd>}
      </div>
    </dl>
  );
}

function HealthRing({ score, locale }) {
  const hasScore = Number.isFinite(score);
  const label = hasScore ? `Visible condition ${formatValue(score, locale)} out of 100` : "Condition score unavailable";
  const fill = hasScore ? Math.max(0, Math.min(100, score)) : 0;
  return (
    <div className="project-ring" style={{ "--project-ring-value": `${fill}%` }} role="img" aria-label={label}>
      <div>
        <strong>{hasScore ? formatValue(score, locale) : "—"}</strong>
        {hasScore && <small>/100</small>}
      </div>
    </div>
  );
}

function ProjectDialog({ api, onClose, onSaved, project: existing }) {
  const dialogRef = useRef(null);
  const nameRef = useRef(null);
  const id = useId();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!dialogRef.current.open) dialogRef.current.showModal();
    nameRef.current.focus();
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    if (!fields.get("name").trim()) {
      setError("Enter a name for the area you want to inspect.");
      nameRef.current.focus();
      return;
    }
    setSaving(true);
    setError("");
    try {
      const project = await api(existing ? projectPath(existing.id) : "/projects", {
        method: existing ? "PATCH" : "POST",
        json: {
          name: fields.get("name").trim(),
          type: fields.get("type"),
          address: fields.get("address").trim() || null,
          notes: fields.get("notes").trim() || null,
          criticality: fields.get("criticality"),
        },
      });
      onSaved(project);
    } catch (requestError) {
      setError(requestError.message || "We couldn’t save the project. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <dialog ref={dialogRef} className="project-dialog" aria-labelledby={id} onClose={onClose} onCancel={(event) => { if (saving) event.preventDefault(); }}>
      <form onSubmit={handleSubmit}>
        <h2 id={id}>{existing ? "Edit project" : "New project"}</h2>
        <p>Give the area a name you’ll recognise on your next visit.</p>
        <label className="project-field">Project name<input ref={nameRef} name="name" defaultValue={existing?.name} required maxLength={120} placeholder="e.g. Shop entrance" /></label>
        <div className="project-form-row">
          <label className="project-field">Area type
            <select name="type" defaultValue={existing?.type ?? "building"}>
              {Object.entries(PROJECT_TYPES).map(([key, [label]]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
          <label className="project-field">Importance
            <select name="criticality" defaultValue={existing?.criticality ?? "normal"}>
              <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
            </select>
          </label>
        </div>
        <label className="project-field">Address <small>Optional</small><input name="address" maxLength={300} defaultValue={existing?.address ?? ""} /></label>
        <label className="project-field">Notes <small>Optional</small><textarea name="notes" rows={3} maxLength={5000} defaultValue={existing?.notes ?? ""} /></label>
        {error && <p className="project-error" role="alert">{error}</p>}
        <div className="project-actions project-actions-end">
          <button className="project-button project-button-neutral" type="button" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="project-button" type="submit" disabled={saving}>{saving ? "Saving…" : existing ? "Save changes" : "Create project"}</button>
        </div>
      </form>
    </dialog>
  );
}

export function ProjectsPage({ api, navigate, t, locale }) {
  const [search, setSearch] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const load = useCallback(async (signal) => {
    const projects = await api("/projects", { signal });
    const latest = await Promise.allSettled(projects.map(({ id }) => api(`${projectPath(id)}/inspections`, { signal })));
    return projects.map((project, index) => ({
      ...project,
      latest: latest[index].status === "fulfilled" ? latest[index].value[0] : null,
      historyAvailable: latest[index].status === "fulfilled",
    }));
  }, [api]);
  const request = usePageData(load);
  const query = search.trim().toLocaleLowerCase(locale);
  const matches = request.data?.filter((project) => (
    [project.name, project.address, PROJECT_TYPES[project.type]?.[0]].some((value) => value?.toLocaleLowerCase(locale).includes(query))
  ));

  return (
    <div className="projects-page">
      <header className="project-banner">
        <div>
          <h1>{t?.("projects", "Your projects") ?? "Your projects"}</h1>
          <p>Keep an inspection history for each place you look after.</p>
        </div>
        <button className="project-button" type="button" onClick={() => setDialogOpen(true)}><Icon name="plus" /> New project</button>
      </header>
      {request.loading || request.error ? <PageStatus request={request} /> : (
        <>
          {request.data.length > 0 && (
            <div className="project-toolbar">
              <label htmlFor="project-search">Find a project</label>
              <input id="project-search" type="search" placeholder="Search by name, place, or type" value={search} onChange={(e) => setSearch(e.target.value)} />
              <p role="status">{matches.length} {matches.length === 1 ? "project" : "projects"}</p>
            </div>
          )}
          {!matches.length && (
            <section className="project-card project-empty">
              <span className="project-type-icon"><Icon name="folder" /></span>
              <h2>{request.data.length ? "No matching projects" : "Make a place for your first inspection"}</h2>
              <p>{request.data.length ? "Try a different name, address, or area type." : "Create a project for a home, shop, or structure to save photos and compare changes over time."}</p>
              <button type="button" className="project-button project-button-neutral" onClick={() => request.data.length ? setSearch("") : setDialogOpen(true)}>
                {request.data.length ? "Clear search" : "Create a project"}
              </button>
            </section>
          )}
          <div className="project-grid">
            {matches.map((project) => {
              const [type, icon] = PROJECT_TYPES[project.type] ?? PROJECT_TYPES.other;
              return (
                <PageLink key={project.id} className="project-card project-tile" navigate={navigate} to={projectPath(project.id)}>
                  <div className="project-tile-top">
                    <span className="project-type-icon"><Icon name={icon} /></span>
                    <InspectionPriority inspection={project.latest} historyAvailable={project.historyAvailable} />
                  </div>
                  <div>
                    <p className="project-caption">{type}</p>
                    <h2>{project.name}</h2>
                    {project.address && <p className="project-address">{project.address}</p>}
                  </div>
                  <div className="project-tile-bottom">
                    <HealthRing score={project.latest?.overall_score} locale={locale} />
                    <div><strong>Last inspection</strong><small>{project.latest ? formatDate(project.latest.created_at, locale) : project.historyAvailable ? "No inspection yet" : "History unavailable"}</small></div>
                    <span className="project-arrow" aria-hidden="true">→</span>
                  </div>
                </PageLink>
              );
            })}
          </div>
        </>
      )}
      {dialogOpen && <ProjectDialog api={api} onClose={() => setDialogOpen(false)} onSaved={(project) => navigate(projectPath(project.id), { state: { projectCreated: true } })} />}
    </div>
  );
}

function HealthTrend({ inspections, locale }) {
  const scored = inspections.filter((item) => Number.isFinite(item.overall_score));
  const available = [...new Set(scored.map((item) => item.dataset))];
  const [chosenType, setChosenType] = useState("");
  const type = available.includes(chosenType) ? chosenType : available[0];
  const points = scored.filter((item) => item.dataset === type).reverse();
  const width = 600;
  const left = 36;
  const right = 18;
  const bottom = 145;
  const top = 13;
  const coordinates = points.map((item, index) => ({
    id: item.id,
    x: points.length === 1 ? (left + width - right) / 2 : left + index * (width - left - right) / (points.length - 1),
    y: bottom - (bottom - top) * item.overall_score / 100,
  }));

  return (
    <section className="project-card project-trend">
      <div className="project-section-heading">
        <div><h2>Condition over time</h2><p>Inspections with a score for every photo, grouped by type.</p></div>
        {available.length > 1 && (
          <label className="project-field project-trend-filter">Inspection type
            <select value={type} onChange={(e) => setChosenType(e.target.value)}>
              {available.map((key) => <option value={key} key={key}>{INSPECTION_TYPES[key] ?? "Other inspection"}</option>)}
            </select>
          </label>
        )}
      </div>
      {points.length ? (
        <>
          <svg className="project-trend-chart" viewBox={`0 0 ${width} 160`} role="img"
            aria-label={`Visible condition scores, oldest first: ${points.map((item) => formatValue(item.overall_score, locale)).join(", ")} out of 100`}>
            {[0, 25, 50, 75, 100].map((value) => {
              const y = bottom - (bottom - top) * value / 100;
              return <g key={value}><text x={left - 9} y={y} dominantBaseline="middle" textAnchor="end">{value}</text><line x1={left} y1={y} x2={width - right} y2={y} /></g>;
            })}
            {coordinates.length > 1 && <polyline points={coordinates.map(({ x, y }) => `${x},${y}`).join(" ")} />}
            {coordinates.map(({ x, y, id }) => <circle key={id} cx={x} cy={y} r="5" />)}
          </svg>
          <div className="project-chart-dates">
            <span>{formatDate(points[0].created_at, locale)}</span>
            <span>{points.length > 1 ? formatDate(points.at(-1).created_at, locale) : formatValue(points[0].overall_score, locale) + "/100"}</span>
          </div>
        </>
      ) : <p className="project-inset">The chart will appear after an inspection scores every photo.</p>}
    </section>
  );
}

function LatestInspection({ summary, api, projectId, navigate, locale }) {
  const path = reviewPath(projectId, summary.id);
  const load = useCallback((signal) => api(path, { signal }), [api, path]);
  const request = usePageData(load);
  const photo = request.data?.photos?.[0];
  return (
    <section className="project-photo-gallery">
      <div className="project-section-heading">
        <div>
          <h2>Latest inspection</h2>
          <p><time dateTime={summary.created_at}>{formatDate(summary.created_at, locale)}</time> · {INSPECTION_TYPES[summary.dataset] ?? "Inspection"}</p>
        </div>
        <PageLink to={path} navigate={navigate}>Open report</PageLink>
      </div>
      <ConditionSummary inspection={summary} locale={locale} />
      {request.loading && <p role="status">Loading inspection photos…</p>}
      {request.error && <p role="status">The latest photo could not be loaded. Open the report to try again.</p>}
      {photo && <PhotoCard photo={photo} api={api} locale={locale} reviewGuidance={INSPECTION_PHOTO_GUIDANCE[summary.dataset]} />}
      <p className="project-report-limit">Based on visible damage only. A structural assessment requires a qualified inspection.</p>
    </section>
  );
}

export function ProjectDetailPage({ api, navigate, projectId, locationState, locationHash, locale }) {
  const path = projectPath(projectId);
  const load = useCallback((signal) => Promise.all([api(path, { signal }), api(`${path}/inspections`, { signal })]), [api, path]);
  const request = usePageData(load);
  const [action, setAction] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!request.loading && locationHash === "#inspection-history") {
      document.getElementById("inspection-history")?.scrollIntoView();
    }
  }, [request.loading, locationHash]);

  async function deleteProject() {
    setDeleting(true);
    setError("");
    try {
      await api(path, { method: "DELETE" });
      navigate("/projects", { replace: true });
    } catch (failure) {
      setError(failure.message || "We couldn’t delete this project. Please try again.");
    } finally {
      setDeleting(false);
    }
  }
  if (request.loading || request.error) return <div className="projects-page"><PageStatus request={request} back="/projects" navigate={navigate} /></div>;
  const [project, inspections] = request.data;
  const [type] = PROJECT_TYPES[project.type] ?? PROJECT_TYPES.other;
  const latest = inspections[0];
  const latestFullyAssessed = inspections.find((inspection) => Number.isFinite(inspection.overall_score));
  return (
    <div className="projects-page">
      <nav className="project-breadcrumb" aria-label="Breadcrumb">
        <PageLink to="/projects" navigate={navigate}>Projects</PageLink><span aria-hidden="true">/</span><span aria-current="page">{project.name}</span>
      </nav>
      {locationState?.projectCreated && <p className="project-notice" role="status">Project created. Add photos when you’re ready.</p>}
      {locationState?.inspectionDeleted && <p className="project-notice" role="status">Inspection deleted.</p>}
      <header className="project-banner">
        <div>
          <h1>{project.name}</h1>
          <p className="project-caption">{type}{project.address && ` · ${project.address}`}</p>
          {project.notes && <p className="project-notes">{project.notes}</p>}
        </div>
        <div className="project-actions">
          <PageLink className="project-button" to={inspectPath(projectId)} navigate={navigate}><Icon name="plus" /> Inspect</PageLink>
          <button type="button" className="project-button project-button-neutral" onClick={() => setAction("edit")}>Edit project</button>
          <button type="button" className="project-button project-button-danger-quiet" onClick={() => { setError(""); setAction("delete"); }}>Delete project</button>
        </div>
      </header>
      {latest && <LatestInspection key={latest.id} summary={latest} api={api} projectId={projectId} navigate={navigate} locale={locale} />}
      {latestFullyAssessed && latestFullyAssessed.id !== latest?.id && (
        <section className="project-card project-section-heading">
          <div>
            <h2>Latest fully assessed inspection</h2>
            <p><time dateTime={latestFullyAssessed.created_at}>{formatDate(latestFullyAssessed.created_at, locale)}</time> · {INSPECTION_TYPES[latestFullyAssessed.dataset] ?? "Inspection"} · {formatValue(latestFullyAssessed.overall_score, locale)}/100</p>
          </div>
          <PageLink to={reviewPath(projectId, latestFullyAssessed.id)} navigate={navigate}>Open full assessment</PageLink>
        </section>
      )}
      <HealthTrend inspections={inspections} locale={locale} />
      <section className="project-card project-history" id="inspection-history">
        <div className="project-section-heading"><h2>Inspection history</h2><span>{inspections.length} {inspections.length === 1 ? "inspection" : "inspections"}</span></div>
        {!inspections.length ? <p className="project-inset">Start an inspection to add the first photos to this history.</p> : (
          <ul className="project-history-list">
            {inspections.map((inspection) => (
              <li key={inspection.id}>
                <PageLink className="project-history-entry" to={reviewPath(projectId, inspection.id)} navigate={navigate}>
                  <div>
                    <h3><time dateTime={inspection.created_at}>{formatDate(inspection.created_at, locale)}</time></h3>
                    <p>{INSPECTION_TYPES[inspection.dataset] ?? "Inspection"} · {inspection.photo_count} {inspection.photo_count === 1 ? "photo" : "photos"}</p>
                    <p className="project-history-summary">{inspection.summary_text}</p>
                  </div>
                  <HealthRing score={inspection.overall_score} locale={locale} />
                  <InspectionPriority inspection={inspection} />
                  <span className="project-arrow" aria-hidden="true">→</span>
                </PageLink>
              </li>
            ))}
          </ul>
        )}
      </section>
      {action === "edit" && <ProjectDialog api={api} project={project} onClose={() => setAction(null)} onSaved={() => { setAction(null); request.retry(); }} />}
      {action === "delete" && <DeleteDialog kind="project" deleting={deleting} error={error} onDelete={deleteProject} onClose={() => setAction(null)} />}
    </div>
  );
}

function SelectedPhoto({ file, index, count, disabled, move, remove }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    const thumbnail = URL.createObjectURL(file);
    setUrl(thumbnail);
    return () => URL.revokeObjectURL(thumbnail);
  }, [file]);
  return (
    <li className="project-upload-card">
      <div className="project-upload-preview">
        {url && <img src={url} alt="" />}
        <span aria-label={`Position ${index + 1}`}>{index + 1}</span>
      </div>
      <div><strong>{file.name}</strong><small>Photo {index + 1}</small></div>
      <div className="project-upload-controls">
        <button type="button" className="project-icon-button" disabled={disabled || index === 0} aria-label={`Move ${file.name} earlier`} onClick={() => move(index, -1)}><Icon name="up" size={16} /></button>
        <button type="button" className="project-icon-button" disabled={disabled || index === count - 1} aria-label={`Move ${file.name} later`} onClick={() => move(index, 1)}><Icon name="down" size={16} /></button>
        <button type="button" className="project-icon-button" disabled={disabled} aria-label={`Remove ${file.name}`} onClick={() => remove(index)}><Icon name="close" size={16} /></button>
      </div>
    </li>
  );
}

function InspectionUpload({ api, navigate, project, initialType }) {
  const [type, setType] = useState(initialType);
  const [files, setFiles] = useState([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState(null);
  const [rejected, setRejected] = useState([]);
  const nextId = useRef(0);
  const inputRef = useRef(null);
  const uploadRequest = useRef(null);

  useEffect(() => () => uploadRequest.current?.abort(), []);

  function append(incoming) {
    if (busy || !incoming?.length) return;
    const accepted = [];
    const skipped = [];
    for (const original of incoming) {
      const extension = original.name.split(".").at(-1).toLowerCase();
      const mime = original.type || PHOTO_FORMATS[extension];
      if (!Object.values(PHOTO_FORMATS).includes(mime)) {
        skipped.push(original.name);
        continue;
      }
      const file = original.type ? original : new File([original], original.name, { type: mime, lastModified: original.lastModified });
      accepted.push({ id: nextId.current++, file });
    }
    const slots = MAX_PHOTOS - files.length;
    const warnings = [];
    if (skipped.length) warnings.push(`Choose JPEG, PNG, or WebP for ${skipped.join(", ")}.`);
    if (accepted.length > slots) warnings.push(`Only ${MAX_PHOTOS} photos fit in one inspection.`);
    setNotice(warnings.join(" "));
    setError(null);
    setRejected([]);
    setFiles([...files, ...accepted.slice(0, slots)]);
  }

  function move(index, offset) {
    setFiles((current) => {
      const ordered = [...current];
      const [item] = ordered.splice(index, 1);
      ordered.splice(index + offset, 0, item);
      return ordered;
    });
  }

  async function submit(event) {
    event.preventDefault();
    if (!files.length || uploadRequest.current) return;
    const controller = new AbortController();
    uploadRequest.current = controller;
    setBusy(true);
    setError(null);
    setRejected([]);
    const body = new FormData();
    body.append("dataset", type);
    files.forEach(({ file }) => body.append("images", file));
    try {
      const result = await api(`${projectPath(project.id)}/inspections`, { method: "POST", body, signal: controller.signal });
      if (!controller.signal.aborted) {
        navigate(reviewPath(project.id, result.id), { state: { uploadIssues: result.errors ?? [], inspectionCreated: true } });
      }
    } catch (requestError) {
      if (controller.signal.aborted) return;
      const issues = requestError.detail?.errors;
      if (Array.isArray(issues)) setRejected(issues);
      const technical = !requestError.status || requestError.status >= 500;
      const message = requestError.status === 503
        ? "Photo analysis is temporarily unavailable. Your selected photos are ready to retry."
        : requestError.message || "Please try again.";
      setError({ technical, message });
    } finally {
      uploadRequest.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return (
    <form className="project-card project-upload-form" onSubmit={submit} aria-busy={busy}>
      <div className="project-section-heading"><div><h2>Add your photos</h2><p>Use even light, hold the camera steady, and keep the damaged area in focus. Upload close-ups in the order you took them.</p></div></div>
      <label className="project-field">What are you looking at?
        <select value={type} onChange={(event) => setType(event.target.value)} disabled={busy} aria-describedby="inspection-photo-guidance">
          {Object.entries(INSPECTION_TYPES).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
        </select>
      </label>
      <p className="project-inset" id="inspection-photo-guidance">{INSPECTION_PHOTO_GUIDANCE[type]}</p>
      <div className={`project-dropzone ${dragging ? "project-dropzone-active" : ""}`}
        onDragOver={(event) => { event.preventDefault(); if (!busy) setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => { event.preventDefault(); setDragging(false); append(event.dataTransfer.files); }}>
        <span className="project-type-icon"><Icon name="upload" /></span>
        <strong>Drop your photos here</strong>
        <small>JPEG, PNG, or WebP · up to {MAX_PHOTOS} photos</small>
        <input type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" multiple hidden ref={inputRef}
          onChange={(event) => { append(event.target.files); event.target.value = ""; }} />
        <button type="button" className="project-button project-button-neutral" onClick={() => inputRef.current.click()} disabled={busy}>Browse photos</button>
      </div>
      {notice && <p className="project-notice" role="status">{notice}</p>}
      {files.length > 0 && <ol className="project-upload-list" aria-label="Selected photos in order">
        {files.map(({ id, file }, index) => <SelectedPhoto key={id} file={file} index={index} count={files.length} disabled={busy}
          move={move} remove={(at) => setFiles((current) => current.filter((_, position) => position !== at))} />)}
      </ol>}
      {error && (
        <div className="project-error" role="alert">
          {error.technical && <strong>Analysis failed</strong>}
          <p>{error.message}</p>
        </div>
      )}
      <UploadIssues issues={rejected} />
      {busy && <div className="project-progress" role="status"><span>Uploading and checking your photos…</span><progress aria-label="Inspection in progress" /></div>}
      <div className="project-actions project-actions-end">
        <button type="submit" className="project-button" disabled={busy || !files.length}>
          {busy ? "Checking photos…" : error?.technical ? "Retry analysis" : files.length ? `Check ${files.length} ${files.length === 1 ? "photo" : "photos"}` : "Check photos"}
        </button>
      </div>
    </form>
  );
}

export function InspectPage({ api, navigate, projectId }) {
  const path = projectPath(projectId);
  const load = useCallback((signal) => api(path, { signal }), [api, path]);
  const request = usePageData(load);
  const preferredType = new URLSearchParams(window.location.search).get("type");
  const defaultType = ["house", "shop", "market", "building"].includes(request.data?.type) ? "walls" : "dacl10k";
  const initialType = Object.hasOwn(INSPECTION_TYPES, preferredType) ? preferredType : defaultType;
  return (
    <div className="projects-page">
      <PageLink className="project-back" to={path} navigate={navigate}>← Back to project</PageLink>
      {request.loading || request.error ? <PageStatus request={request} back="/projects" navigate={navigate} /> : (
        <>
          <header className="project-banner"><div><h1>New inspection</h1><p>{request.data.name}</p></div></header>
          <InspectionUpload api={api} navigate={navigate} project={request.data} initialType={initialType} />
        </>
      )}
    </div>
  );
}

function UploadIssues({ issues }) {
  if (!issues?.length) return null;
  return (
    <div className="project-notice" role="status">
      <strong>{issues.length} {issues.length === 1 ? "photo could not be included" : "photos could not be included"}</strong>
      <ul>{issues.map(({ filename, detail }, index) => <li key={`${filename}-${index}`}><strong>{filename}</strong> · {detail}</li>)}</ul>
    </div>
  );
}

function ProtectedPhoto({ api, path, alt }) {
  const [image, setImage] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    let url;
    api.media(path, { signal: controller.signal }).then(
      (file) => {
        if (controller.signal.aborted) return;
        url = URL.createObjectURL(file);
        setImage({ path, url });
      },
      () => {
        if (!controller.signal.aborted) setImage({ path, unavailable: true });
      },
    );
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [api, path]);
  if (image?.path === path && image.url) return <img src={image.url} alt={alt} loading="lazy" />;
  if (image?.path === path && image.unavailable) return <p>Photo preview unavailable.</p>;
  return <p role="status">Loading photo…</p>;
}

function PhotoCard({ photo, api, locale, preview = false, reviewGuidance }) {
  const hasPreview = preview && photo.thumbnail_url && photo.thumbnail_url !== photo.image_url;
  const [view, setView] = useState(hasPreview ? "preview" : "original");
  const variants = { preview: photo.thumbnail_url, original: photo.image_url ?? photo.thumbnail_url, overlay: photo.overlay_url };
  const labels = { preview: "Photo preview", original: "Original photo", overlay: "Photo with marked areas" };
  const findings = [...photo.findings].sort((a, b) => b.percent - a.percent);
  const explanation = photo.score == null && !photo.uncertain
    ? "Damage severity is unavailable for this inspection type. A qualified inspector can assess the area."
    : photo.explanation;
  return (
    <article className="project-card project-photo-card">
      <div className="project-photo-media">
        <ProtectedPhoto key={view} api={api} path={variants[view]} alt={`${labels[view]} for ${photo.filename}`} />
      </div>
      <div className="project-photo-body">
        <div className="project-section-heading"><h3>{photo.filename}</h3><Priority priority={photo.priority} uncertain={photo.uncertain} /></div>
        {(photo.overlay_url || hasPreview) && <div className="project-photo-variants project-no-print" role="group" aria-label={`View options for ${photo.filename}`}>
          {hasPreview && <button type="button" aria-pressed={view === "preview"} onClick={() => setView("preview")}>Preview</button>}
          <button type="button" aria-pressed={view === "original"} onClick={() => setView("original")}>Original photo</button>
          {photo.overlay_url && <button type="button" aria-pressed={view === "overlay"} onClick={() => setView("overlay")}>Overlay</button>}
        </div>}
        <div>
          <h4>Visible deterioration</h4>
          {photo.severity && photo.score != null && <p>Severity · {photo.severity}</p>}
          {explanation && <p>{explanation}</p>}
          {photo.uncertain && reviewGuidance && <p>{reviewGuidance}</p>}
        </div>
        {findings.length > 0 && !photo.uncertain && (
          <ul className="project-findings">
            {findings.map(({ label, percent }, index) => (
              <li key={`${label}-${index}`}>
                <div><span>{label}</span><strong>{formatValue(percent, locale)}%</strong></div>
                <span className="project-finding-track" aria-hidden="true"><span style={{ width: `${Math.max(0, Math.min(100, percent))}%` }} /></span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </article>
  );
}

function Recommendations({ inspection, projectId, navigate }) {
  const recommendations = inspection.photos.filter((photo) => (
    photo.uncertain || (photo.damage_percent > 0 && PRIORITIES[photo.priority])
  )).sort((left, right) => (
    (PRIORITIES[left.priority]?.order ?? 3) - (PRIORITIES[right.priority]?.order ?? 3)
    || right.damage_percent - left.damage_percent
  ));
  return (
    <section className="project-card project-recommendations">
      <h2>What to review next</h2>
      {inspection.uncertain_photo_count > 0 && <p>{INSPECTION_PHOTO_GUIDANCE[inspection.dataset]}</p>}
      {recommendations.length ? (
        <ol>
          {recommendations.map((photo) => (
            <li key={photo.id}>
              <div className="project-section-heading"><h3>{photo.filename}</h3><Priority priority={photo.priority} uncertain={photo.uncertain} /></div>
              {!photo.uncertain && <strong>{PRIORITIES[photo.priority].action}</strong>}
            </li>
          ))}
        </ol>
      ) : <p>There are no ranked repairs for this inspection. Keep photos of the same area for the next visit.</p>}
      {inspection.uncertain_photo_count > 0 && (
        <div className="project-actions project-no-print">
          <PageLink className="project-button project-button-neutral" to={inspectPath(projectId, inspection.dataset)} navigate={navigate}>Upload follow-up photos</PageLink>
        </div>
      )}
    </section>
  );
}

function Comparison({ inspection, previous, projectId, navigate, locale }) {
  const score = inspection.overall_score;
  const previousScore = previous?.overall_score;
  const comparable = Number.isFinite(score) && Number.isFinite(previousScore);
  const difference = comparable ? Math.round((score - previousScore) * 100) / 100 : null;
  const direction = difference === 0 ? "Stable" : difference > 0 ? "Better" : "Worse";
  return (
    <section className="project-card project-comparison">
      <h2>Compare with previous full assessment</h2>
      {comparable ? <p><strong>{direction}</strong> · {difference === 0 ? "Same visible-condition score" : `${formatValue(Math.abs(difference), locale)} ${Math.abs(difference) === 1 ? "point" : "points"} ${difference > 0 ? "higher" : "lower"}`} than {formatDate(previous.created_at, locale)}.</p> : (
        <p>{previous ? "This inspection needs a full score before it can be compared." : "A previous full assessment of the same type will appear here when available."}</p>
      )}
      {previous && <PageLink className="project-back project-no-print" to={reviewPath(projectId, previous.id)} navigate={navigate}>View previous full assessment →</PageLink>}
    </section>
  );
}

function DeleteDialog({ kind = "inspection", onDelete, onClose, deleting, error }) {
  const id = useId();
  const dialog = useRef(null);
  useEffect(() => { if (!dialog.current.open) dialog.current.showModal(); }, []);
  return (
    <dialog className="project-dialog project-no-print" ref={dialog} aria-labelledby={id} onClose={onClose} onCancel={(event) => { if (deleting) event.preventDefault(); }}>
      <h2 id={id}>Delete this {kind}?</h2>
      <p>{kind === "project" ? "This permanently removes the project, its inspections, and all their photos." : "This removes the record and its photos from the project."}</p>
      {error && <p className="project-error" role="alert">{error}</p>}
      <div className="project-actions project-actions-end">
        <button type="button" className="project-button project-button-neutral" disabled={deleting} onClick={onClose}>Cancel</button>
        <button type="button" className="project-button project-button-destructive" disabled={deleting} onClick={onDelete}>{deleting ? "Deleting…" : `Delete ${kind}`}</button>
      </div>
    </dialog>
  );
}

export function InspectionReviewPage({ api, navigate, projectId, inspectionId, locationState, locale }) {
  const projectUrl = projectPath(projectId);
  const inspectionUrl = reviewPath(projectId, inspectionId);
  const load = useCallback((signal) => Promise.all([
    api(projectUrl, { signal }), api(inspectionUrl, { signal }), api(`${projectUrl}/inspections`, { signal }),
  ]), [api, projectUrl, inspectionUrl]);
  const request = usePageData(load);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  async function deleteInspection() {
    setDeleting(true);
    setError("");
    try {
      await api(inspectionUrl, { method: "DELETE" });
      navigate(projectUrl, { state: { inspectionDeleted: true }, replace: true });
    } catch (requestError) {
      setError(requestError.message || "We couldn’t delete this inspection. Try again.");
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="projects-page project-report-page">
      <PageLink className="project-back project-no-print" to={projectUrl} navigate={navigate}>← Back to project</PageLink>
      {request.loading || request.error ? <PageStatus request={request} back="/projects" navigate={navigate} /> : (() => {
        const [project, inspection, history] = request.data;
        const currentIndex = history.findIndex((item) => item.id === inspection.id);
        const previous = currentIndex === -1 ? undefined : history.slice(currentIndex + 1).find((item) => (
          item.dataset === inspection.dataset && Number.isFinite(item.overall_score)
        ));
        return (
          <>
            {locationState?.inspectionCreated && <p role="status" className="project-notice project-no-print">Inspection saved.</p>}
            <UploadIssues issues={locationState?.uploadIssues} />
            <header className="project-banner">
              <div>
                <p className="project-caption">{project.name}</p>
                <h1>Inspection report</h1>
                <p><time dateTime={inspection.created_at}>{formatDate(inspection.created_at, locale)}</time> · {INSPECTION_TYPES[inspection.dataset] ?? "Inspection"}</p>
              </div>
              <div className="project-actions project-no-print">
                <button type="button" className="project-button" onClick={() => window.print()}>Print or save PDF</button>
                <button type="button" className="project-button project-button-danger-quiet" onClick={() => { setError(""); setDeleteOpen(true); }}>Delete</button>
              </div>
            </header>
            <ConditionSummary inspection={inspection} locale={locale} />
            <p>{inspection.summary_text}</p>
            <section className="project-photo-gallery">
              <div className="project-section-heading"><h2>Inspection photos</h2><span>{inspection.photo_count} {inspection.photo_count === 1 ? "photo" : "photos"}</span></div>
              <div className="project-photo-grid">
                {inspection.photos.map((photo, index) => <PhotoCard key={photo.id} photo={photo} api={api} locale={locale} preview={index > 0} reviewGuidance={INSPECTION_PHOTO_GUIDANCE[inspection.dataset]} />)}
              </div>
            </section>
            <Recommendations inspection={inspection} projectId={projectId} navigate={navigate} />
            <Comparison inspection={inspection} previous={previous} projectId={projectId} navigate={navigate} locale={locale} />
            <p className="project-report-limit">Based on visible damage only. A structural assessment requires a qualified inspection.</p>
            {deleteOpen && <DeleteDialog deleting={deleting} error={error} onDelete={deleteInspection} onClose={() => setDeleteOpen(false)} />}
          </>
        );
      })()}
    </div>
  );
}

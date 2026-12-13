import React, { useEffect, useRef, useState } from "react";
import "./style.css";

const API_URL = import.meta.env.VITE_API_URL || "/api";
const DATASETS = [
  { id: "dacl10k", label: "DACL10K · infrastructure" },
  { id: "walls", label: "Wall defects" },
  { id: "facade", label: "Building facade" },
  { id: "corrosion", label: "Corrosion condition" },
  { id: "floodnet", label: "FloodNet" },
];
const PRIORITY_ORDER = ["urgent", "planned", "monitor"];

export default function TechnicalDashboard({ t }) {
  const [dataset, setDataset] = useState("dacl10k");
  const [areaName, setAreaName] = useState("");
  const [files, setFiles] = useState([]);
  const [report, setReport] = useState(null);
  const [model, setModel] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [selectedOverlayIndex, setSelectedOverlayIndex] = useState(0);
  const cameraVideoRef = useRef(null);
  const cameraStreamRef = useRef(null);

  useEffect(() => {
    let active = true;
    fetch(`${API_URL}/model/metadata?dataset=${encodeURIComponent(dataset)}`)
      .then(async (response) => {
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail || "Could not read model status");
        return payload;
      })
      .then((payload) => {
        if (active) setModel(payload);
      })
      .catch((requestError) => {
        if (active) setModel({ model_loaded: false, error: requestError.message });
      });
    setReport(null);
    return () => {
      active = false;
    };
  }, [dataset]);

  useEffect(() => {
    if (cameraOpen && cameraVideoRef.current && cameraStreamRef.current) {
      cameraVideoRef.current.srcObject = cameraStreamRef.current;
    }
  }, [cameraOpen]);

  useEffect(
    () => () => {
      cameraStreamRef.current?.getTracks().forEach((track) => track.stop());
    },
    [],
  );

  function addFiles(fileList) {
    const selected = Array.from(fileList || []).filter((file) =>
      ["image/jpeg", "image/png", "image/webp"].includes(file.type),
    );
    if (selected.length !== Array.from(fileList || []).length) {
      setError("Only JPEG, PNG, and WebP image files are accepted.");
      return;
    }
    if (selected.length + files.length > 40) {
      setError("An inspection can contain up to 40 photos.");
      return;
    }
    setError("");
    setFiles((current) => [...current, ...selected]);
    setReport(null);
  }

  async function openCamera() {
    setCameraError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Camera capture requires a secure browser context (localhost or HTTPS).");
      return;
    }
    try {
      cameraStreamRef.current = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      });
      setCameraOpen(true);
    } catch (cameraRequestError) {
      setCameraError(`Could not access the camera: ${cameraRequestError.message}`);
    }
  }

  function closeCamera() {
    setCameraOpen(false);
    cameraStreamRef.current?.getTracks().forEach((track) => track.stop());
    cameraStreamRef.current = null;
  }

  function capturePhoto() {
    const video = cameraVideoRef.current;
    if (!video?.videoWidth || !video.videoHeight) {
      setCameraError("The camera is not ready yet. Wait for the preview and try again.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      setCameraError("The browser could not prepare an image canvas.");
      return;
    }
    context.drawImage(video, 0, 0);
    canvas.toBlob((blob) => {
      if (!blob) {
        setCameraError("The captured frame could not be encoded as an image.");
        return;
      }
      addFiles([new File([blob], `camera-${Date.now()}.jpg`, { type: "image/jpeg" })]);
      setCameraError("");
      closeCamera();
    }, "image/jpeg", 0.92);
  }

  async function analyze(selectedFiles, selectedDataset) {
    if (!selectedFiles.length) return;
    setLoading(true);
    setError("");
    setReport(null);
    const formData = new FormData();
    selectedFiles.forEach((file) => formData.append("images", file));
    formData.append("dataset", selectedDataset);
    formData.append("area_name", areaName.trim() || "Inspection area");
    formData.append("include_overlay", "true");
    const requestStartedAt = performance.now();
    try {
      const response = await fetch(`${API_URL}/analyze`, {
        method: "POST",
        body: formData,
      });
      const payload = await response.json();
      if (!response.ok) {
        const detail = payload.detail;
        const message =
          typeof detail === "string"
            ? detail
            : detail?.message || "Inspection failed";
        const invalidFiles = detail?.errors
          ?.map((item) => `${item.filename}: ${item.detail}`)
          .join("; ");
        throw new Error(invalidFiles ? `${message} ${invalidFiles}` : message);
      }
      setReport({
        ...payload,
        client_latency_ms: Math.round((performance.now() - requestStartedAt) * 10) / 10,
      });
      setSelectedOverlayIndex(0);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  async function analyzeSample() {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${import.meta.env.BASE_URL}samples/steel-1-original.jpg`);
      if (!response.ok) throw new Error("The sample photo could not be loaded.");
      const photo = new File([await response.blob()], "steel-sample.jpg", { type: "image/jpeg" });
      setDataset("corrosion");
      setFiles([photo]);
      await analyze([photo], "corrosion");
    } catch (failure) {
      setError(failure.message);
      setLoading(false);
    }
  }

  function exportReport() {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `urban-skin-${dataset}-inspection.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  const photos = report?.ranked_photos ?? [];
  const selectedPhoto = photos[selectedOverlayIndex];
  const scoredPhotoCount = photos.filter((photo) => Number.isFinite(photo.condition_score)).length;
  const allPhotosScored = photos.length > 0 && scoredPhotoCount === report.image_count;
  const uncertainPhotoCount = photos.filter((photo) => photo.uncertain).length;
  const reviewSummary = uncertainPhotoCount === 1
    ? "1 photo needs review"
    : `${uncertainPhotoCount} photos need review`;
  const highestPriority = PRIORITY_ORDER.find((item) => (
    (item !== "monitor" || allPhotosScored) && report?.priority_counts?.[item] > 0
  ));

  return (
    <section className="shell" aria-labelledby="inspection-demo-title">
      <section className="hero" id="top">
        <div className="hero-copy">
          <h1 id="inspection-demo-title">{t("technicalDemo", "Inspection demo")}</h1>
          <p className="subtitle">
            Review a sequence of inspection photos, compare predicted damage
            coverage, and identify which images need attention first.
          </p>
        </div>
      </section>

      <section className="workspace">
        <div className="section-heading">
          <div>
            <h2>Upload an image sequence</h2>
          </div>
          <div className="workspace-actions">
            <button className="secondary-button" type="button" onClick={analyzeSample} disabled={loading}>Analyze sample photo</button>
            <button className="secondary-button" type="button" onClick={openCamera} disabled={loading}>
              Use camera
            </button>
          </div>
        </div>
        {cameraError && <p className="error-message" role="alert">{cameraError}</p>}

        <form className="inspection-form" onSubmit={(event) => { event.preventDefault(); analyze(files, dataset); }}>
          <div className="form-grid">
            <label className="field">
              <span>Dataset / inspection type</span>
              <select
                value={dataset}
                onChange={(event) => {
                  const nextDataset = event.target.value;
                  if (nextDataset !== dataset && files.length > 0) {
                    setFiles([]);
                    setError("Selected photos were cleared because each dataset requires its matching model.");
                  }
                  setDataset(nextDataset);
                }}
              >
                {DATASETS.map((item) => (
                  <option key={item.id} value={item.id}>{item.label}</option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Area name <small>(optional)</small></span>
              <input
                value={areaName}
                onChange={(event) => setAreaName(event.target.value)}
                maxLength={100}
                placeholder="e.g. North bridge, section A"
              />
            </label>
          </div>

          <label
            className={`dropzone ${dragging ? "dragging" : ""}`}
            onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              addFiles(event.dataTransfer.files);
            }}
          >
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              multiple
              onChange={(event) => addFiles(event.target.files)}
            />
            <span className="upload-icon">↑</span>
            <strong>Drop inspection photos here</strong>
            <span className="drop-copy">or browse files · up to 40 images per inspection</span>
            <span className="file-types">JPG&nbsp;&nbsp; PNG&nbsp;&nbsp; WEBP</span>
          </label>

          {files.length > 0 && (
            <div className="file-list">
              <div className="file-list-heading">
                <strong>{files.length} photo{files.length === 1 ? "" : "s"} selected</strong>
                <button type="button" className="text-button" onClick={() => { setFiles([]); setReport(null); }}>
                  Clear selection
                </button>
              </div>
              <div className="file-chips">
                {files.map((file, index) => (
                  <span className="file-chip" key={`${file.name}-${index}`}>
                    <span>{String(index + 1).padStart(2, "0")}</span>{file.name}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="form-footer">
            <div className={`model-status ${model?.model_loaded ? "ready" : "missing"}`}>
              <span />
              {model?.model_loaded
                ? `${model.architecture} ready`
                : model?.error || "No checkpoint for this inspection type"}
            </div>
            <button className="primary-button" type="submit" disabled={!files.length || loading || !model?.model_loaded}>
              {loading ? "Analyzing photos…" : `Analyze ${files.length || ""} photo${files.length === 1 ? "" : "s"}`}
              <span aria-hidden="true">→</span>
            </button>
          </div>
        </form>

        {error && <p className="error-message" role="alert">{error}</p>}
      </section>

      {report && (
        <section className="report">
          {report.errors?.length > 0 && (
            <p className="error-message" role="status">
              {report.errors.length} photo{report.errors.length === 1 ? "" : "s"} skipped:
              {" "}{report.errors.map((item) => `${item.filename} (${item.detail})`).join("; ")}
            </p>
          )}
          <div className="section-heading report-title">
            <div>
              <p className="eyebrow">INSPECTION SUMMARY · {report.dataset.toUpperCase()}</p>
              <h2>{report.area_name}</h2>
            </div>
            <div className="report-actions">
              <span className="client-latency">Browser round-trip {report.client_latency_ms} ms</span>
              <button className="secondary-button" type="button" onClick={exportReport}>
                Export JSON <span>↓</span>
              </button>
            </div>
          </div>
          <div className="summary-grid">
            <article className="summary-card">
              <span className="card-label">PHOTOS REVIEWED</span>
              <strong>{report.image_count}</strong>
              <small>in this inspection</small>
            </article>
            <article className="summary-card">
              <span className="card-label">AVERAGE PREDICTED AREA</span>
              <strong>{report.average_affected_area_percent}%</strong>
              <small>non-background pixel coverage</small>
            </article>
            <article className="summary-card">
              <span className="card-label">AVERAGE CONDITION ESTIMATE</span>
              <strong>{allPhotosScored ? `${report.average_condition_score}/100` : "N/A"}</strong>
              <small>
                {scoredPhotoCount} of {report.image_count} {report.image_count === 1 ? "photo" : "photos"} scored.
              </small>
            </article>
            <article className={`summary-card priority-card ${highestPriority ?? "screening"}`}>
              <span className="card-label">HIGHEST ESTIMATED PRIORITY</span>
              <strong>{highestPriority ?? (uncertainPhotoCount > 0 ? "Needs review" : "Screening")}</strong>
              {highestPriority && (
                <small>{report.priority_counts.urgent} urgent · {report.priority_counts.planned} planned</small>
              )}
              {uncertainPhotoCount > 0 && <small>{reviewSummary}</small>}
              {!highestPriority && uncertainPhotoCount === 0 && <small>Scene class coverage only</small>}
            </article>
          </div>

          <article className="report-panel">
            <div className="panel-heading">
              <div><p className="eyebrow">CLASS DISTRIBUTION</p><h3>Average predicted pixel coverage</h3></div>
              <span>Across {report.image_count} photos</span>
            </div>
            <div className="class-bars">
              {Object.entries(report.average_class_percentages)
                .sort((left, right) => right[1] - left[1])
                .map(([name, value]) => (
                  <div className="class-row" key={name}>
                    <span className="class-name">{name.replaceAll("_", " ")}</span>
                    <span className="bar-track"><span style={{ width: `${Math.min(value, 100)}%` }} /></span>
                    <strong>{value.toFixed(2)}%</strong>
                  </div>
                ))}
            </div>
          </article>

          <article className="report-panel">
            <div className="panel-heading overlay-heading">
                <div><p className="eyebrow">MODEL OUTPUT</p><h3>Predicted class mask</h3></div>
                <label className="overlay-picker">
                  <span>Photo</span>
                  <select
                    value={selectedOverlayIndex}
                    onChange={(event) => setSelectedOverlayIndex(Number(event.target.value))}
                  >
                    {report.ranked_photos.map((photo, index) => (
                      <option key={`${photo.filename}-${index}`} value={index}>
                        {photo.filename}
                      </option>
                    ))}
                  </select>
                </label>
            </div>
            {selectedPhoto?.overlay_data_url ? (
                <img
                  className="prediction-overlay"
                  src={selectedPhoto.overlay_data_url}
                  alt={`Predicted class mask for ${selectedPhoto.filename}`}
                />
            ) : (
                <p className="overlay-unavailable">No mask preview was returned for this photo.</p>
            )}
            {selectedPhoto?.explanation && (
              <p className="overlay-caption">{selectedPhoto.explanation}</p>
            )}
            <p className="overlay-caption">
                Colors show predicted foreground classes blended over the uploaded photo. This is a model output, not ground truth.
            </p>
          </article>

          <article className="report-panel">
            <div className="panel-heading">
              <div><p className="eyebrow">PHOTO REVIEW</p><h3>Attention ranking</h3></div>
              <span>Sorted by estimated priority and area</span>
            </div>
            <div className="table-scroll">
              <table>
                <thead><tr><th>PHOTO</th><th>PRIORITY</th><th>CONDITION</th><th>PREDICTED AREA</th><th>TOP CLASSES</th><th>LATENCY</th></tr></thead>
                <tbody>
                  {report.ranked_photos.map((photo, index) => {
                    const topClasses = Object.entries(photo.class_percentages)
                      .filter(([, value]) => value > 0)
                      .sort((left, right) => right[1] - left[1])
                      .slice(0, 2);
                    return (
                      <tr key={`${photo.filename}-${index}`}>
                        <td><span className="rank-number">{String(index + 1).padStart(2, "0")}</span>{photo.filename}</td>
                        <td>
                          <span className={`priority-pill ${photo.priority ?? "screening"}`}>
                            {photo.uncertain ? "Needs review" : photo.priority ?? "Screening"}
                          </span>
                        </td>
                        <td>{photo.condition_score === null ? "—" : `${photo.condition_score}/100`}</td>
                        <td>{photo.affected_area_percent.toFixed(2)}%</td>
                        <td>{topClasses.map(([name, value]) => `${name}: ${value.toFixed(1)}%`).join(" · ") || "No foreground"}</td>
                        <td>{photo.latency_ms} ms</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </article>
          <p className="disclaimer">
            Predictions are research estimates from locally trained models. Pixel coverage and confidence are not calibrated defect probabilities; verify findings with a qualified inspection.
          </p>
        </section>
      )}

      <footer className="footer">
        <span>URBAN SKIN · DEEP LEARNING + MLOPS</span>
        <span>Local-first · Dataset-specific models · Human review required</span>
      </footer>

      {cameraOpen && (
        <div className="camera-backdrop" role="presentation">
          <section className="camera-dialog" role="dialog" aria-modal="true" aria-labelledby="camera-title">
            <div className="panel-heading">
              <div><p className="eyebrow">LIVE CAPTURE</p><h3 id="camera-title">Take an inspection photo</h3></div>
              <button className="text-button" type="button" onClick={closeCamera}>Close</button>
            </div>
            <video ref={cameraVideoRef} autoPlay playsInline muted />
            {cameraError && <p className="error-message" role="alert">{cameraError}</p>}
            <div className="camera-actions">
              <button className="secondary-button" type="button" onClick={closeCamera}>Cancel</button>
              <button className="primary-button" type="button" onClick={capturePhoto}>Capture photo</button>
            </div>
          </section>
        </div>
      )}
    </section>
  );
}

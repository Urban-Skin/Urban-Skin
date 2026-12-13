import React, { useEffect, useState } from "react";
import "./developer.css";

const labels = { dacl10k: "DACL10K", walls: "Walls", facade: "Facade", corrosion: "Corrosion", floodnet: "FloodNet" };
const models = { tiny_unet: "Tiny U-Net", residual_unet: "Residual U-Net" };
const value = (number, digits = 4) => Number.isFinite(number) ? number.toFixed(digits) : "—";

export default function DeveloperPage({ api }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api("/developer/results", { signal: controller.signal })
      .then(setData)
      .catch((failure) => {
        if (!controller.signal.aborted) setError(failure.message);
      });
    return () => controller.abort();
  }, [api]);

  const report = data?.report;
  const results = report?.results ?? [];
  const modelName = (row) => `${labels[row.dataset] ?? row.dataset} · ${models[row.architecture] ?? row.architecture}`;
  const classRows = Object.entries(results[selected]?.per_class ?? {});
  const benchmark = report?.benchmark;

  return (
    <div className="developer-page">
      <div className="developer-intro">
        <h1>Developer workspace</h1>
        <p>Local model evaluations and serving status.</p>
      </div>
      {error && <p role="alert">{error}</p>}
      {!data && !error && <p role="status">Loading local experiment results…</p>}
      {data && (
        <>
          <section className="developer-panel" aria-labelledby="runtime-heading">
            <h2 id="runtime-heading">API status</h2>
            <p>API {data.api_status === "ok" ? "online" : data.api_status}. <a href={data.mlflow_url} target="_blank" rel="noreferrer">Open local MLflow</a></p>
            <ul className="developer-status">
              {data.models.map((model) => (
                <li key={model.dataset}>
                  {labels[model.dataset] ?? model.dataset}: {model.available ? `${model.format.toUpperCase()} file available` : "Checkpoint missing"}
                </li>
              ))}
            </ul>
          </section>
          <section className="developer-panel" aria-labelledby="results-heading">
            <h2 id="results-heading">Model comparison</h2>
            {results.length > 0 ? (
              <div className="developer-table" tabIndex={0} role="region" aria-label="Model comparison table">
                <table>
                  <thead><tr><th>Model</th><th>Split</th><th>Images</th><th>mIoU</th><th>Dice</th><th>Precision</th><th>Recall</th><th>Parameters</th><th>Size</th><th>CPU latency</th></tr></thead>
                  <tbody>
                    {results.map((row, index) => (
                      <tr key={`${row.run_id ?? row.dataset}-${index}`}>
                        <th scope="row">{modelName(row)}<small>{row.variant}</small></th>
                        <td>{row.split}</td><td>{row.samples ?? "—"}</td><td>{value(row.mean_iou)}</td>
                        <td>{value(row.mean_dice)}</td><td>{value(row.precision)}</td><td>{value(row.recall)}</td>
                        <td>{Number.isFinite(row.parameter_count) ? row.parameter_count.toLocaleString() : "—"}</td>
                        <td>{Number.isFinite(row.size_bytes) ? `${(row.size_bytes / 1024).toFixed(1)} KiB` : "—"}</td>
                        <td>{Number.isFinite(row.latency_ms) ? `${value(row.latency_ms, 2)} ms` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p>There are no local evaluations to display.</p>}
            {report?.notes?.map((note) => <p className="developer-note" key={note}>{note}</p>)}
          </section>
          {results.length > 0 && (
            <section className="developer-panel" aria-labelledby="classes-heading">
              <h2 id="classes-heading">Per-class results</h2>
              <label>
                Evaluation
                <select value={selected} onChange={(event) => setSelected(Number(event.target.value))}>
                  {results.map((row, index) => (
                    <option key={index} value={index}>{modelName(row)} · {row.variant} · {row.split}</option>
                  ))}
                </select>
              </label>
              {classRows.length > 0 ? (
                <div className="developer-table" tabIndex={0} role="region" aria-label="Per-class results table">
                  <table>
                    <thead><tr><th>Class</th><th>IoU</th><th>Dice</th><th>Precision</th><th>Recall</th></tr></thead>
                    <tbody>{classRows.map(([name, metrics]) => (
                      <tr key={name}><th scope="row">{name}</th><td>{value(metrics.iou)}</td><td>{value(metrics.dice)}</td><td>{value(metrics.precision)}</td><td>{value(metrics.recall)}</td></tr>
                    ))}</tbody>
                  </table>
                </div>
              ) : <p>Per-class metrics were unavailable for this evaluation.</p>}
            </section>
          )}
          {benchmark && (
            <section className="developer-panel" aria-labelledby="benchmark-heading">
              <h2 id="benchmark-heading">CPU forward-pass benchmark</h2>
              <p>{benchmark.checkpoint} · {benchmark.runtime}</p>
              <dl className="developer-benchmark">
                <div><dt>PyTorch median</dt><dd>{value(benchmark.pytorch_ms, 3)} ms</dd></div>
                <div><dt>ONNX Runtime median</dt><dd>{value(benchmark.onnx_ms, 3)} ms</dd></div>
                <div><dt>Pixel class agreement</dt><dd>{value(benchmark.pixel_class_agreement * 100, 1)}%</dd></div>
              </dl>
              <p className="developer-note">{benchmark.input}. Compare these measurements within this run.</p>
            </section>
          )}
        </>
      )}
    </div>
  );
}

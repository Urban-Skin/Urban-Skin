import React from "react";

const paths = {
  brand: "M3 20V7l6-4v17M9 12l6-4v12m0-5 6-4v9",
  folder: "M3 6h7l2 2h9v12H3z",
  clipboard: "M8 5H5v16h14V5h-3M8 3h8v4H8zm0 9h8m-8 4h5",
  code: "m8 7-5 5 5 5m8-10 5 5-5 5m-3-12-2 14",
  user: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2a8 8 0 0 1 16 0v2",
  house: "m3 11 9-8 9 8m-2-1v11H5V10m5 11v-6h4v6",
  shop: "M4 10v11h16V10M3 10l2-6h14l2 6H3zm6 11v-6h6v6",
  building: "M5 21V3h14v18M3 21h18M9 7h1m4 0h1m-6 4h1m4 0h1m-5 10v-5h4v5",
  bridge: "M3 16h18M5 20V8m14 12V8M5 10a7 7 0 0 0 14 0M9 16v-3m6 3v-3",
  road: "M7 3 3 21m14-18 4 18M12 3v3m0 4v3m0 4v4",
  other: "m12 3 9 9-9 9-9-9z",
  camera: "M3 7h4l2-3h6l2 3h4v13H3zm13 6a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z",
  upload: "M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4",
  scan: "M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M7 12h10",
  plus: "M12 5v14M5 12h14",
  arrow: "M4 12h15m-6-6 6 6-6 6",
  left: "M20 12H5m6-6-6 6 6 6",
  alert: "m12 3 10 18H2zm0 6v5m0 3h.01",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 6v6l4 2",
  eye: "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  close: "m6 6 12 12m-12 0L18 6",
  up: "M12 19V5m-6 6 6-6 6 6",
  down: "M12 5v14m-6-6 6 6 6-6",
};

export default function Icon({ name, size = 18, className }) {
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"
      aria-hidden="true" focusable="false">
      <path d={paths[name] ?? paths.other} />
    </svg>
  );
}

import type { Metadata } from "next";

// Temporary page for reviewing the final showroom exterior renders.
// Not linked from the site and kept out of search engines; delete the
// folder (and public/exterior-preview) once the exterior is signed off.
export const metadata: Metadata = {
  title: "Showroom exterior preview | Leonith",
  robots: { index: false, follow: false },
};

const views = [
  { file: "D-front", title: "Front view", note: "Centred on the entrance, as the camera will start." },
  { file: "D-gate", title: "Entrance", note: "The rounded pillar and wall either side of the doors." },
  { file: "D-sizes", title: "Sizes sign", note: "All seven sizes in raised lettering on the right-hand wall." },
  { file: "D-dusk-front", title: "Front view at dusk", note: "Interior lit, logo and sizes washed with warm light." },
  { file: "D-dusk-gate", title: "Entrance at dusk", note: "" },
  { file: "D-dusk-sizes", title: "Sizes sign at dusk", note: "" },
];

export default function ExteriorPreview() {
  return (
    <main style={{ background: "#111", color: "#eee", minHeight: "100vh", padding: "48px 24px" }}>
      <div style={{ maxWidth: 1280, margin: "0 auto" }}>
        <p style={{ letterSpacing: "0.2em", fontSize: 12, opacity: 0.6, margin: 0 }}>TEMPORARY PREVIEW</p>
        <h1 style={{ fontSize: 36, fontWeight: 500, margin: "8px 0 8px" }}>Leonith showroom exterior</h1>
        <p style={{ opacity: 0.7, margin: "0 0 40px" }}>
          Final renders, by day and at dusk. Click any image to open it at full size.
        </p>
        {views.map((view) => (
          <figure key={view.file} style={{ margin: "0 0 48px" }}>
            <a href={`/exterior-preview/${view.file}.jpg`} target="_blank" rel="noreferrer">
              {/* eslint-disable-next-line @next/next/no-img-element -- review page, full-size originals */}
              <img
                src={`/exterior-preview/${view.file}.jpg`}
                alt={view.title}
                width={2560}
                height={1440}
                style={{ width: "100%", height: "auto", display: "block", borderRadius: 6 }}
              />
            </a>
            <figcaption style={{ marginTop: 12 }}>
              <strong style={{ fontWeight: 500 }}>{view.title}</strong>
              {view.note && <span style={{ opacity: 0.6 }}> · {view.note}</span>}
            </figcaption>
          </figure>
        ))}
      </div>
    </main>
  );
}

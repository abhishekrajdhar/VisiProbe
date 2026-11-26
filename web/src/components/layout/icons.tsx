// Line icons (24px grid, currentColor). Drawn for VisiProbe; no icon font or external request.
import type { SVGProps } from "react";

const base = (p: SVGProps<SVGSVGElement>) => ({ width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true, ...p });

export const Icon = {
  home: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M3 11 12 4l9 7" /><path d="M5 10v10h14V10" /><path d="M10 20v-6h4v6" /></svg>,
  factory: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M3 20V9l5 3V9l5 3V6l8 4v10z" /><path d="M7 16h2M12 16h2M17 16h1" /></svg>,
  validate: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><rect x="3" y="4" width="13" height="16" rx="2" /><path d="M7 9h5M7 13h3" /><circle cx="17.5" cy="15.5" r="3.5" /><path d="m20 18 2 2" /></svg>,
  evaluate: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8M12 16v4" /><path d="m7 12 3-3 2 2 4-4" /></svg>,
  analyze: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></svg>,
  trophy: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M8 4h8v5a4 4 0 0 1-8 0z" /><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8" /></svg>,
  compare: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M12 3v18" /><path d="M5 7h4l-2 6zM15 9h4l-2 6z" /><path d="M5 13a2 2 0 0 0 4 0M15 15a2 2 0 0 0 4 0" /></svg>,
  explore: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><circle cx="11" cy="11" r="6.5" /><path d="m20 20-4.2-4.2" /></svg>,
  shield: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6z" /><path d="m9 12 2 2 4-4" /></svg>,
  alert: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M12 3 2 20h20z" /><path d="M12 10v4M12 17h.01" /></svg>,
  shuffle: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M3 7h4l10 10h4M3 17h4l3-3M14 10l3-3h4" /><path d="m19 5 2 2-2 2M19 15l2 2-2 2" /></svg>,
  audit: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><rect x="5" y="3" width="14" height="18" rx="2" /><path d="M9 3v2h6V3M9 11l2 2 4-4M9 17h6" /></svg>,
  repro: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M20 12a8 8 0 1 1-2.3-5.7" /><path d="M20 4v4h-4" /><path d="M12 8v4l3 2" /></svg>,
  export: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M12 3v12M7 10l5 5 5-5" /><path d="M4 17v3h16v-3" /></svg>,
  book: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z" /><path d="M4 21V5M8 7h7M8 11h7" /></svg>,
  chevron: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="m9 6 6 6-6 6" /></svg>,
  menu: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M4 6h16M4 12h16M4 18h16" /></svg>,
  cube: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M12 3 4 7.5v9L12 21l8-4.5v-9z" /><path d="M4 7.5 12 12l8-4.5M12 12v9" /></svg>,
  camera: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" /></svg>,
  play: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M7 5v14l11-7z" /></svg>,
  stop: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><rect x="6" y="6" width="12" height="12" rx="1.5" /></svg>,
  eye: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></svg>,
  layers: (p: SVGProps<SVGSVGElement>) => <svg {...base(p)}><path d="m12 3 9 5-9 5-9-5z" /><path d="m3 13 9 5 9-5" /></svg>,
};
export type IconName = keyof typeof Icon;

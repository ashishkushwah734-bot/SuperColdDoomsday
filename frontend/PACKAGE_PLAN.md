# Frontend Package & Configuration Plan (`frontend/`)

**Owner Branch:** `feat/frontend-ui`  
**Status:** `Blueprint Only` — Do not generate `package.json` or `tsconfig.json` until code implementation starts.

---

## 1. Planned Runtime Framework & Dependencies

| Package | Version Target | Purpose |
|---|---|---|
| `next` | `^15.1.0` | App Router mobile-first web app (`src/app/`), zero-install browser experience |
| `react` / `react-dom` | `^19.0.0` | UI component runtime for camera uploader, BBox viewer, and Question Sheet |
| `lucide-react` | `^0.468.0` | Clean clinical/action icons (camera, crop zoom, shield, download, check) |
| `jspdf` | `^2.5.2` | Client-side printable/downloadable Billing Desk Question Sheet PDF export (no server storage needed) |
| `html2canvas` *(or native Canvas 2D)* | `^1.4.1` | Exporting cropped BBox proof + polite Question Sheet as shareable PNG for caregivers |

---

## 2. Planned Dev & Testing Dependencies

| Package | Version Target | Purpose |
|---|---|---|
| `typescript` | `^5.7.0` | Strict static typing mirroring Pydantic v2 schemas in `src/types/audit.ts` |
| `tailwindcss` | `^3.4.15` *(or `^4.0`)* | Responsive mobile-counter styling and print-sheet CSS media rules |
| `eslint` / `eslint-config-next` | `^15.1.0` | Next.js & accessibility linting |
| `vitest` + `@testing-library/react` + `@testing-library/jest-dom` | Latest compatible | Unit & interaction tests for `CaptureUploader`, `BBoxViewer`, and `QuestionSheetExport` |
| `@types/react` / `@types/react-dom` / `@types/node` | Latest compatible | TypeScript definitions |

---

## 3. Planned `npm` Scripts

- `dev`: `next dev --turbopack` — Local mobile-responsive development server (`localhost:3000`)
- `build`: `next build` — Production Next.js build verification
- `start`: `next start` — Serve production build
- `lint`: `next lint` — Lint rules check
- `typecheck`: `tsc --noEmit` — Strict TypeScript check
- `test`: `vitest run` — Execute all tests in `frontend/tests/`

---

## 4. Planned `tsconfig.json` & `next.config` Settings

- `tsconfig.json`: `"strict": true`, `"noUncheckedIndexedAccess": true`, path alias `"@/*": ["./src/*"]`.
- `next.config`: Configure `images.unoptimized: true` (since bill photos are handled as ephemeral client `Blob`/`ObjectURL`s and base64 crop previews without Next image proxy caching, preserving DPDP Act 2023 privacy).
- **Theme Tokens (`src/app/globals.css`):** High-contrast clinical daylight theme optimized for harsh indoor nursing-home lighting (high-legibility `#0F172A` slate ink on `#F8FAFC` frost paper, calm `#0D9488` / `#00E676` verification accents, amber `#D97706` clarification highlights—avoiding harsh alarmist red banners).

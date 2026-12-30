/**
 * FILE: frontend/src/components/BBoxViewer.tsx
 * MODULE / OWNER BRANCH: feat/frontend-ui
 * STATUS: Blueprint Only (No executable code yet)
 *
 * PURPOSE:
 * Renders uploaded bill and discharge-summary page images alongside interactive [0, 1000]
 * normalized 2D bounding-box overlays and zoomed evidence crops for instant counter verification.
 *
 * ROLE & BEHAVIOR IN THE PROJECT:
 * - Responsibilities: Convert normalized [ymin, xmin, ymax, xmax] (0..1000) Gemini coordinates into responsive percentage/SVG overlays, smoothly pan/zoom to the active finding's evidence box, and support side-by-side bill vs discharge comparison.
 * - Inputs: Page image URLs (local ObjectURLs or cropped preview data URIs), active Finding evidence references, and page selection callbacks.
 * - Outputs: Interactive pan/zoom canvas or responsive SVG overlay highlighting exact flagged rows and clinical timeline sentences.
 * - Collaborators (Upstream / Downstream): frontend/src/app/audit/[sessionId]/page.tsx, frontend/src/components/FindingCard.tsx, frontend/src/types/audit.ts.
 * - Edge Cases & Failure Behavior: Guard against missing local image previews after page reload by showing graceful crop fallback or re-attach notice; clamp invalid BBox ranges safely within [0, 1000].
 *
 * PLANNED TEST COVERAGE (Must pass before any future push):
 * - Verify [250, 100, 350, 900] maps to exact 25% top, 10% left, 10% height, 80% width overlay box.
 * - Verify switching selected finding updates highlighted page tab and active BBox coordinates.
 * - Verify missing or degenerate zero-area BBox coordinates do not throw division-by-zero errors.
 */

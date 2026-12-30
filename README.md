<p align="center">
  <img src="./assets/logo/logo-dark-bg.png" alt="SuperColdDoomsday — MedRecon AI" width="520" />
</p>

# MedRecon AI — Out-of-Pocket Hospital Bill & Discharge-Summary Auditor

**Team:** SuperColdDoomsday | **Event:** ACM CODENITE 2027  
**Repository:** `https://github.com/ashishkushwah734-bot/SuperColdDoomsday.git`  
**Status:** `Blueprint Only` — Architectural scaffolding and structured module specs (zero executable code yet).

---

## Why MedRecon AI Exists

In India, **42.7%** of Total Health Expenditure is paid out of pocket (MoHFW NHA 2023–24), and at least **30% (~40 crore citizens)** lack health insurance coverage (NITI Aayog *Missing Middle* report). When families pay cash at Tier-2 and Tier-3 private nursing homes, they receive multi-page thermal or dot-matrix itemized bills packed with opaque codes (`CSSD`, `RMO`, unbundled labs) while under discharge pressure.

**MedRecon AI** bridges this gap with **zero hospital IT/EHR integration**:
- Caregivers snap photos of the **itemized bill** and **discharge summary** in a mobile browser.
- **OpenCV (CLAHE + de-skew)** cleans degraded prints and **masks top-header PII** locally (DPDP Act 2023 compliance).
- **Gemini 2.5 Flash** extracts strict Pydantic JSON line items, clinical timestamps, and normalized `[0, 1000]` 2D bounding boxes.
- **Deterministic Python `Decimal` math** verifies every quantity, rate, subtotal, GST line, and duplicate row (**0% LLM math**).
- **Cross-document temporal rules + NPPA/CGHS SQLite lookup** check ward-transfer carryovers, unbundled lab panels, and statutory NPPA ceilings vs. advisory CGHS reference rates.
- Families receive a calm, non-accusatory **Billing Desk Question Sheet** with side-by-side cropped visual proof in **< 90 seconds** (projected `~$0.015` / `~₹1.30` per 10-page packet).

---

## Tech Stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | Next.js (App Router), React, TypeScript, Tailwind CSS | Mobile-first camera/upload UI, local PII preview, BBox crop viewer, Question Sheet PDF/PNG export |
| **Backend & CV** | Python 3.11+, FastAPI, OpenCV (`CLAHE`), Pillow, Pydantic v2 | REST API, perspective de-warping, thermal contrast cleanup, local header PII masking |
| **AI / Extraction** | Google Gemini 2.5 Flash (REST / `google-genai`) | Structured JSON extraction + normalized `[ymin, xmin, ymax, xmax]` `[0, 1000]` bounding boxes |
| **Reconciliation & DB** | Python `Decimal`, SQLite, `RapidFuzz` | Zero-LLM arithmetic verification, temporal ward/device rules, NPPA/CGHS tariff matching |

---

## Contributors & Feature Branch Mapping

| Contributor (Editable) | Assigned Branch | Owned Directories & Modules |
|---|---|---|
| `ashishkushwah734-bot` *(Repo Lead, Editable)* | `feat/frontend-ui` | `frontend/` — Next.js App Router, camera uploader, client JPEG compression/redaction, BBox viewer, Question Sheet export |
| `Contributor 2` *(Editable)* | `feat/cv-ai-extraction` | `backend/app/cv/`, `backend/app/ai/` — OpenCV CLAHE pre-processing, local PII masker, Gemini 2.5 Flash JSON + BBox extractor |
| `Contributor 3` *(Editable)* | `feat/reconciliation-engine` | `backend/app/engine/` — Python `Decimal` math verifier, cross-doc temporal sync, lab/shorthand unbundling, polite Question Sheet synthesizer |
| `Contributor 4` *(Editable)* | `feat/tariff-db-and-api` | `backend/app/core/`, `backend/app/schemas/`, `backend/app/db/`, `backend/app/api/`, `scripts/` — SQLite NPPA/CGHS DB, RapidFuzz matcher, 15-min RAM store, FastAPI endpoints |

---

## Repository Structure

```text
SuperColdDoomsday/
├── assets/logo/                 # Team SuperColdDoomsday logo pack (PNG, SVG, favicon, preview.html)
├── docs/                        # Reference brief, pitch deck v2, and speaker Q&A script
├── frontend/                    # Next.js App Router blueprint (feat/frontend-ui)
│   ├── PACKAGE_PLAN.md          # Planned npm dependencies, scripts, and config targets
│   ├── src/                     # Blueprint .ts/.tsx/.css files (JSDoc specs only)
│   └── tests/                   # Planned frontend test suites (JSDoc specs only)
├── backend/                     # FastAPI + CV + Engine + DB blueprint
│   ├── PACKAGE_PLAN.md          # Planned Python packages and test commands
│   ├── requirements.txt         # Commented dependency specification
│   ├── app/
│   │   ├── api/                 # FastAPI route blueprints (feat/tariff-db-and-api)
│   │   ├── core/                # Config & 15-min RAM TTL store (feat/tariff-db-and-api)
│   │   ├── schemas/             # Pydantic v2 schema blueprints (feat/tariff-db-and-api)
│   │   ├── db/                  # SQLite schema, NPPA/CGHS seed, RapidFuzz (feat/tariff-db-and-api)
│   │   ├── cv/                  # OpenCV CLAHE & local PII masking (feat/cv-ai-extraction)
│   │   ├── ai/                  # Gemini 2.5 Flash structured extractor (feat/cv-ai-extraction)
│   │   └── engine/              # Decimal math, temporal sync, unbundling, Q-sheet (feat/reconciliation-engine)
│   └── tests/                   # Unit, integration, and 25-bill synthetic suite blueprints
├── scripts/                     # Commented bootstrap script & synthetic evaluation runner spec
├── .github/workflows/ci.yml     # Commented CI pipeline blueprint
├── .env.example                 # Commented environment variable blueprint
├── ARCHITECTURE.md              # 5-stage system architecture, DPDP & low-liability guardrails
├── CONTRIBUTING.md              # Git branching workflow, PR gates, and contributor ownership
└── AGENT_WORKFLOW_RULES.md      # Hard rules for AI coding assistants and human developers
```

---

## Reference Documents

- [Research & Validation Brief](./docs/research_brief.md)
- [Final Hackathon Deck v2](./docs/final_hackathon_deck_v2.pptx)
- [Speaker Script & Judge Q&A](./docs/speaker_script_and_qa.md)
- [Team Logo Preview](./assets/logo/preview.html)

---

## Core Guardrails (Non-Negotiable)

1. **Zero LLM Arithmetic:** All calculations (`qty * unit_rate = line_total`, subtotals, GST, duplicates) execute strictly in Python `Decimal`.
2. **DPDP Act 2023 Ephemeral Privacy:** Patient Name, Phone, and UHID/Aadhaar are masked before cloud inference; raw images live only in ephemeral RAM with a **15-minute auto-purge**.
3. **Low-Liability Language:** Outputs are framed solely as polite factual questions for the billing clerk—never accusing fraud, illegality, or clinical malpractice.
4. **Statutory vs. Advisory Separation:** Hard regulatory ceiling alerts apply only to **NPPA DPCO** scheduled items; **CGHS** tariffs are displayed strictly as transparent public reference baselines.

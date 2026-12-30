# Speaker Script & Judge Q&A: MedRecon AI (ACM CODENITE 2027)

**Project:** MedRecon AI — Out-of-Pocket Hospital Bill & Discharge-Summary Contradiction Auditor  
**Target Pitch Format:** Designed for a **3-Minute Core Pitch** (with clearly marked **`[+2 MIN EXTENSION]`** blocks if your slot is **5 Minutes**).  
**Pacing Target:** ~145–155 words per minute (calm, authoritative, judge-focused).

---

## Part 1: Slide-by-Slide Timed Pitch Script

### Slide 1 — Title Page
**Timing:** `0:00 – 0:15` (15 sec) | *5-Min Slot: `0:00 – 0:20`*

> "Good morning, judges. Imagine waiting at a Tier-2 nursing-home billing counter to take a recovering family member home—and being handed a 10-page thermal bill full of cryptic codes like *CSSD*, *RMO visits*, and unbundled labs, with pressure to pay immediately. We are **[Team Name]**, and we built **MedRecon AI**—a smartphone-first cash-desk hospital bill auditor that needs zero hospital IT integration."

---

### Slide 2 — MedRecon AI: Cash-Desk Bill Auditor (Problem, Solution & Uniqueness)
**Timing:** `0:15 – 0:55` (40 sec) | *5-Min Slot: `0:20 – 1:25`*

> "Even today, **42.7% of India's total health expenditure** comes directly out of family pockets, and NITI Aayog estimates **30%—around 40 crore Indians—have zero health insurance**. When these families use private hospitals—which cost roughly **seven times more than public care**—they face blind cash checkouts.
>
> Existing tools miss this entirely. **NHCX** and **Vitraya** serve insurers over digital hospital EHRs. **ClaimBuddy** serves insured policy claims. **Goodbill** is US-only. None of them read a crumpled Indian nursing-home printout at a cash counter.
>
> **MedRecon AI** fills that exact gap. Using our **Next.js mobile-first web app**, a caregiver snaps photos of the itemized bill and discharge summary right in the browser. In under 90 seconds, we return a calm **Billing Desk Question Sheet**—highlighting 3 to 5 high-confidence mismatches with an interactive bounding-box viewer and downloadable PDF proof."

**`[+2 MIN EXTENSION — Add 25s for 5-Min Format]`**
> "Why does that happen? Because incumbents rely on hospital cooperation—and hospitals have zero incentive to buy software that lowers their own invoices. Our system requires **zero EHR access, zero hospital onboarding**, and directly addresses markups that NPPA audits have shown can reach **1,737%** on everyday consumables."

---

### Slide 3 — Technical Approach (Architecture & Stack)
**Timing:** `0:55 – 1:40` (45 sec) | *5-Min Slot: `1:25 – 2:35`*

> "A standard OCR script fails here because small nursing-home bills have skewed rows, rubber stamps, and narrative discharge notes. So we built a custom **Next.js, React, and Tailwind CSS** mobile web app backed by a **5-stage FastAPI hybrid pipeline**—with zero third-party messaging API dependency or per-message fees.
>
> First, camera captures from our web app go through **OpenCV** de-skewing and CLAHE contrast enhancement for faded thermal text. Second, **Gemini 2.5 Flash** parses both documents into strict **Pydantic JSON schemas**—extracting line items with normalized **2D bounding boxes** alongside a structured clinical timeline.
>
> Third—and this is critical—**an LLM never does arithmetic**. A deterministic Python `Decimal` engine checks every quantity-times-rate, subtotal, and exact duplicate with zero math hallucinations. Fourth, cross-document rules align clinical timestamps—like an ICU-to-general-ward transfer on Day 3—against daily room charges, detect unbundled lab sub-tests like Hemoglobin billed alongside CBC, and match items against our local SQLite database of **NPPA statutory ceilings** and **2,584+ CGHS reference tariffs**."

**`[+2 MIN EXTENSION — Add 25s for 5-Min Format]`**
> "Look at the unit specs on the right: by running parallel 2-page extraction chunks on Gemini 2.5 Flash—priced at 30 cents per million input tokens—our projected raw API cost is roughly **1.5 US cents, or ~₹1.30 per 10-page audit**, with every flagged finding linked back to an exact cropped bounding box from the user's photo."

---

### Slide 4 — Feasibility and Viability (Build, Risks & DPDP Privacy)
**Timing:** `1:40 – 2:15` (35 sec) | *5-Min Slot: `2:35 – 3:35`*

> "This is built for rapid **12-hour hackathon execution**: open government datasets, a modular FastAPI + SQLite stack, and a zero-install mobile web interface accessible across **1.1 billion+ Indian internet users** with zero hospital IT or third-party BSP fees.
>
> Our two biggest risks are **blurred thermal scans** causing false alarms, and **medical-legal liability or data privacy**. We solve both architecturally: low-confidence OCR crops are suppressed by a confidence gate before reaching the user, and every output is framed strictly as a **polite factual question**—never accusing fraud or questioning a doctor's treatment. Under India's **DPDP Act 2023**, patient names, phone numbers, and UHIDs are masked locally on upload, processed in RAM only, and auto-purged within 15 minutes."

**`[+2 MIN EXTENSION — Add 25s for 5-Min Format]`**
> "To validate accuracy without exposing real patient records, our evaluation plan uses a **25-bill physical synthetic benchmark**—printing, stamping, and photographing nursing-home layouts under dim lighting across 15 anomaly cases and 10 clean controls—targeting **≥95% line capture**, **0 false math flags**, and **under 5% false positives** on clean bills."

---

### Slide 5 — Impact and Benefits (Outcome & Question Sheet)
**Timing:** `2:15 – 2:45` (30 sec) | *5-Min Slot: `3:35 – 4:25`*

> "The impact is immediate financial relief for India's **40 crore uninsured missing middle**, where medical bills push an estimated **5.5 crore Indians into poverty every year**.
>
> Instead of an angry argument at the desk, the family holds a calm, one-page sheet like the preview on the right: *'Bill page 2 charges ICU Bed on Days 4 and 5 after a Day 3 ward transfer—could you confirm if this carried over by mistake?'* That turns intimidation into respectful resolution in under two minutes."

**`[+2 MIN EXTENSION — Add 20s for 5-Min Format]`**
> "Economically, it flags arithmetic, duplicate, unbundled, and NPPA-breach items before payment leaves the family's account. Longer-term, we scale via regional Indic voice notes, patient-rights NGO partnerships, and optional B2B2C integration with medical-loan NBFCs and ABDM/NHCX rails."

---

### Slide 6 — Research and References & Closing
**Timing:** `2:45 – 3:00` (15 sec) | *5-Min Slot: `4:25 – 5:00`*

> "Everything in our system is grounded in official **MoHFW National Health Accounts 2023–24**, **NITI Aayog**, **NPPA Pharma Sahi Daam**, **CGHS 2025 tariffs**, and **MeitY DPDP 2023** guidelines. MedRecon AI doesn't need hospitals to change—it puts verified facts directly in a family's hands when they need it most. Thank you—we'd love your questions."

---

## Part 2: Top 10 Tough Judge Questions & Technically Sharp Answers

### 1. *Why do you need a multimodal Vision-LLM instead of standard Tesseract/PaddleOCR plus regex?*
**Answer:** Traditional OCR scrambles multi-column nursing-home tables when rows are skewed, folded, or stamped over—losing which rate belongs to which item. Worse, regex cannot parse free-text discharge prose like *"shifted from ICU to general ward on Day 3 afternoon"* and map it temporally against billing dates. Gemini 2.5 Flash solves layout-aware table extraction and narrative timeline parsing in one structured JSON pass while returning exact `[0, 1000]` bounding boxes for visual proof.

### 2. *LLMs are notorious for bad math and hallucinated numbers. How do you prevent false billing flags?*
**Answer:** We enforce a strict separation of concerns: **the LLM never performs arithmetic or final mismatch verdicts alone**. Python's `Decimal` engine computes 100% of `qty × rate = amount`, subtotals, and exact duplicates deterministically. Cross-document mismatches require deterministic rule verification *plus* legible bounding-box confidence thresholds—suppressing blurry guesses so clean bills stay below our `<5%` false-positive target.

### 3. *Could hospitals threaten defamation lawsuits or claim you are practicing medicine illegally?*
**Answer:** No, because we engineered a strict **Low-Liability Scope Boundary**. MedRecon AI never uses words like *"fraud," "scam,"* or *"overcharging,"* never offers legal advice, and never questions clinical necessity (e.g., whether a test or ICU stay was medically needed). It strictly compares two documents *the hospital itself issued* and formats verifiable discrepancies as polite clarification questions for the billing clerk.

### 4. *CGHS package rates are for central government beneficiaries—aren't private nursing homes legally free to charge more?*
**Answer:** Yes—and our architecture explicitly separates **advisory benchmarks** from **statutory price caps**. CGHS rates (2,584+ revised Oct 2025 procedures) are surfaced purely as transparent public reference context so families know typical baselines. Hard regulatory alerts are reserved strictly for items legally capped nationwide under **NPPA DPCO notifications**—such as coronary stents (₹10,762 BMS / ₹39,186 DES excl. GST), knee implants, and scheduled DPCO formulations.

### 5. *Hospital bills and discharge summaries contain sensitive personal health data. How do you comply with India's DPDP Act 2023?*
**Answer:** Under the DPDP Act 2023, patient bills are protected personal data requiring informed consent and strict safeguards. First, we display a concise plain-language consent notice in English/regional language. Second, before cloud inference, our pre-processor detects and masks top-header identifiers (Patient Name, Phone, Aadhaar/UHID). Third, images are processed strictly in ephemeral RAM/cache with a **15-minute auto-purge**—zero long-term database storage of raw bills.

### 6. *Your own analysis says out-of-pocket patients only experience hospitalization once every few years. How is this viable without recurring B2C SaaS?*
**Answer:** Trying to sell monthly B2C subscriptions for an episodic crisis fails—that's exactly why venture-backed teams ignore this space. Instead, we keep B2C entry **zero-install in any mobile browser** (accessible across India's 1.1B+ internet users with zero app-store friction or messaging BSP fees) via a freemium model: free basic math/ward check sponsored through CSR/patient-advocacy NGOs, plus an optional ₹49 micro-pay-per-detailed-PDF or B2B2C embedding inside health wallets, employer wellness perks, and medical-loan NBFC underwriting workflows.

### 7. *Why can't funded incumbents like Vitraya, ClaimBuddy, or NHCX just add this feature?*
**Answer:** **Incentive misalignment and workflow lock-in.** Vitraya and ClaimBuddy sell to insurers and partner hospitals over formal HL7 FHIR / HMIS integrations; building a consumer tool that challenges a hospital's own cash-desk bills undermines their enterprise sales channel. Meanwhile, Tier-2/3 nursing homes often lack standardized FHIR/HMIS APIs entirely, which is why our zero-integration photo pipeline wins at the cash desk.

### 8. *What does a 10–15 page audit actually cost in API tokens, and how fast does it run on weak Tier-2 hospital mobile data?*
**Answer:** Based on Gemini 2.5 Flash's published pricing (`$0.30/1M` input tokens, `$2.50/1M` output tokens), a typical 10-page packet (~18k input + ~4k output tokens) has a projected raw LLM cost of roughly **`~$0.015` (~₹1.30) per audit** (estimate excluding lightweight cloud hosting, with zero messaging-API BSP charges). To handle poor indoor cellular signals, our Next.js frontend compresses camera captures client-side to lightweight JPEGs and processes 2-page chunks concurrently via REST to stay within our `<90s` end-to-end target.

### 9. *How do you handle Indian medical shorthand and prevent false unbundling or NPPA flags?*
**Answer:** We pair LLM normalization with a curated Indian billing ontology (`CSSD`, `RMO`, `OT`) and lab-panel hierarchy (`CBC` subsumes `Hb/TLC/Platelets`; `LFT` subsumes `SGOT/SGPT`). For NPPA matching, we don't rely on naive keyword hits—we match normalized generic salt/device categories *plus* unit quantity and MRP/GST cues via `RapidFuzz`, and frame ambiguous matches softly (*"Could you share the batch/MRP breakup?"*) rather than asserting a definite violation.

### 10. *What is genuinely working in your prototype vs. what is planned post-hackathon?*
**Answer:** *(Keep this 100% honest to your live repo state at demo time!)* Our end-to-end core pipeline—Next.js/Tailwind mobile camera capture, OpenCV pre-processing, Gemini 2.5 Flash structured ledger & clinical timeline extraction with bounding-box crops, deterministic Python math/ward-shift/unbundling rules, SQLite NPPA/CGHS matching, and calm Question Sheet export—is scoped for immediate 12-hour execution. Post-hackathon roadmap items include scaling the 25-bill physical synthetic stress test, conducting the 48-hour caregiver/clerk field interviews, and adding regional Indic voice summaries.

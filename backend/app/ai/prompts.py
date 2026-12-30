"""
FILE: backend/app/ai/prompts.py
MODULE / OWNER BRANCH: feat/cv-ai-extraction
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Centralizes system instructions and strict schema prompts for Gemini 2.5 Flash page
classification, itemized bill parsing, and discharge-summary clinical timeline extraction.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Define deterministic extraction prompts enforcing Indian nursing-home shorthand preservation (CSSD, RMO, OT), exact printed numeric strings without LLM arithmetic, normalized [ymin, xmin, ymax, xmax] 2D bounding boxes in [0, 1000], and strict low-liability neutrality.
- Inputs: Document type target (itemized_bill, discharge_summary, page_classification) and chunk metadata.
- Outputs: Immutable prompt templates and system instructions passed to google-genai GenerateContentConfig.
- Collaborators (Upstream / Downstream): backend/app/ai/page_classifier.py, backend/app/ai/gemini_extractor.py, AGENT_WORKFLOW_RULES.md.
- Edge Cases & Failure Behavior: Explicitly instruct the model to return confidence < 0.5 and null numeric fields on smeared/illegible thermal ink rather than guessing digits, and prohibit any judgmental words like fraud or overcharge.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify prompt strings explicitly require raw printed numbers with zero LLM arithmetic or total recomputation.
- Verify prompt instructions explicitly specify normalized [ymin, xmin, ymax, xmax] [0, 1000] BBox ordering.
- Verify prompt templates contain zero forbidden accusatory terms and enforce illegible-cell nulling instructions.
"""

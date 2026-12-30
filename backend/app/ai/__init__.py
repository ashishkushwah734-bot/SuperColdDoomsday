"""
FILE: backend/app/ai/__init__.py
MODULE / OWNER BRANCH: feat/cv-ai-extraction
STATUS: Blueprint Only (No executable code yet)

PURPOSE:
Marks backend/app/ai as a Python package encapsulating page classification, low-liability
Gemini 2.5 Flash prompt templates, and parallel structured JSON + BBox extraction.

ROLE & BEHAVIOR IN THE PROJECT:
- Responsibilities: Expose async page classification and multimodal extraction functions to the audit orchestrator.
- Inputs: Masked in-memory images and Gemini configuration settings.
- Outputs: Re-exported classification and structured extraction interfaces.
- Collaborators (Upstream / Downstream): backend/app/ai/prompts.py, backend/app/ai/page_classifier.py, backend/app/ai/gemini_extractor.py.
- Edge Cases & Failure Behavior: Ensure clean module loading during unit tests with mocked Gemini clients and zero hardcoded API credentials.

PLANNED TEST COVERAGE (Must pass before any future push):
- Verify package imports cleanly without triggering live Gemini SDK network calls.
- Verify public symbols match expected API orchestration entrypoints.
- Verify missing GEMINI_API_KEY only triggers explicit validation errors when extraction executes.
"""

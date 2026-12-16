---
name: grad-study-workbench
description: >-
  End-to-end workflow for graduate students and engineers to build a rigorous,
  domain-agnostic study knowledge base and textbook factory from scratch. Use
  whenever the user wants to start learning a new technical/research field,
  diagnose their background and audit seed books without anchoring bias,
  archive open top-university courses locally, design a modular curriculum and
  source-bound blueprint, write PhD-thesis-depth zero-skip study chapters with
  publication-grade matplotlib diagrams and verified reference code, run
  automated QA checks, or export A4 PDFs with KaTeX verification.
---

# Grad Study Workbench Skill

Turn any new academic or engineering domain into a structured, primary-source-grounded study repository and publication-grade textbook pipeline.

## When to Activate
- The user is a new graduate student or engineer entering an unfamiliar domain and asks for a study plan, curriculum, or learning materials.
- The user fills out `00-learner-profile.md` or asks to audit books/papers recommended by a senior/advisor.
- The user asks to discover and archive open university courses into `top-courses/`.
- The user asks to draft, upgrade, plot diagrams for, verify, or export to PDF any module/chapter inside `top-courses/study-docs/`.

## Progressive Reference Loading (Read Only What the Current Phase Needs)
- **Writing / Upgrading Chapters** → Read [references/pedagogical-spec.md](./references/pedagogical-spec.md)
- **Drawing Diagrams / Fixing LaTeX / Exporting PDF** → Read [references/visual-and-latex-rules.md](./references/visual-and-latex-rules.md)
- **Guiding a 0-Background Beginner** → Point the user to [references/beginner-prompts.md](./references/beginner-prompts.md)

---

## Six-Phase Workflow

### Phase 1: Diagnostic Profiling & Anti-Anchoring Audit
1. Check `00-learner-profile.md`. If key fields (prior foundation, seed materials, real goal, staggered time budget) are missing, ask **2–4 targeted questions** instead of guessing.
2. Perform an explicit **Anti-Anchoring Audit** before proposing any schedule:
   - Identify prior habits/topics the learner should *decouple* from (avoid carrying over irrelevant old paradigms).
   - Audit every seed book/repo objectively: specify *which exact chapters to read* (often 20%–40%), *which to skip*, and *what core pillars are missing*.
   - Align the roadmap with real time constraints (e.g., exam/thesis crunch = 3–4h/wk low-friction theory; open window = 10–20h/wk systems/project sprint).
   - Include 3–5 **insider probing questions** the learner can ask their advisor or target engineering team to verify real stack/research priorities.
3. Save the output to `01-learning-roadmap.md`.

### Phase 2: Top-University Four-Quadrant Course Archival
1. Search for **4–8 flagship graduate open courses** (recent 1–2 years from MIT, Stanford, UC Berkeley, CMU, ETH, Princeton, etc.) covering complementary quadrants of the domain:
   - Quadrant 1: From-scratch core fundamentals & implementations
   - Quadrant 2: Systems, performance, efficiency, or deployment
   - Quadrant 3: Data, engineering practice, or real-world workflows
   - Quadrant 4: Theoretical foundations, evaluation, safety, or frontier seminars
2. Write the discovered URLs, PDFs/scripts, and teaching repos into `top-courses/sources.json`.
3. Run the zero-dependency archiver CLI:
   ```bash
   python tools/archive_courses.py all --config top-courses/sources.json --base-dir top-courses
   ```
   If any items time out, run `python tools/archive_courses.py retry --base-dir top-courses`.
4. Document the course matrix in `top-courses/README.md` and verify `top-courses/manifest.json` has accurate counts.

### Phase 3: Curriculum DAG & Blueprint-to-Source Binding
1. Synthesize the global knowledge architecture into `02-curriculum-system.md`:
   - Include a compact Mermaid dependency DAG (`<= 8` module nodes) and separate **Must-Master Core Track** vs **Depth Expansion Track**.
2. Create `top-courses/study-docs/00-文档生成蓝图与模块映射.md`:
   - Embed the v2.0 pedagogical & visual rules (from [references/pedagogical-spec.md](./references/pedagogical-spec.md)).
   - Bind **every single planned chapter** explicitly to local file paths in `top-courses/materials/`, `top-courses/syllabi/`, and `top-courses/code-repos/`.
   - Define a concrete **Exit Gate** (one Assignment test or minimal code reproduction) at the end of every module to prevent passive textbook hoarding.
   - Keep chapter counts strictly synchronized across `02-curriculum-system.md`, `top-courses/README.md`, and `00-文档生成蓝图与模块映射.md`.

### Phase 4: Golden Sample Gate (NEVER Batch-Generate Before Validation)
1. Generate **only 1–2 chapters first** (`M01-1` and `M01-2`), strictly grounded in the bound local primary sources and following [references/pedagogical-spec.md](./references/pedagogical-spec.md).
2. **STOP and ask the learner to actually study those 1–2 chapters** and report every friction point (skipped prerequisite, unclear matrix dimension, overly concise jump, awkward diagram, or unreadable formula).
3. Refine until the learner confirms they can learn smoothly without external lookup, freeze any newly discovered domain rules into `00-文档生成蓝图与模块映射.md`, and **only then** scale to remaining chapters.

### Phase 5: Publication-Grade Diagrams & Zero-Black-Box Code
1. Read [references/visual-and-latex-rules.md](./references/visual-and-latex-rules.md) before plotting.
2. Write a reproducible Python plotting script (saved under `top-courses/study-docs/<Module>/scripts/`) importing `tools/diagram_kit.py`:
   - Render 220–300 DPI PNGs into `assets/<DocID>/`.
   - Enforce `mathtext.fontset = "stixsans"` and `$...$` for all mathematical symbols inside figures.
   - Visually inspect every generated PNG via `read_file` to confirm zero text overlap, zero clipping, clean aspect ratio, and compiled math.
3. Verify every numerical worked example in Python and include a runnable `if __name__ == "__main__":` verification block inside the chapter's reference implementation.

### Phase 6: Automated QA Gate & Verified PDF Export
1. Run static lint + embedded Python execution check:
   ```bash
   python tools/qa_check.py top-courses/study-docs/<ModuleDir> --run-code
   ```
   Fix **all** errors (broken links/images, raw `|` in table math, failing code blocks) and review every backtick-math warning in tables.
2. Export publication-grade A4 PDFs with automatic DOM KaTeX zero-error verification:
   ```bash
   python tools/export_pdf.py top-courses/study-docs/<ModuleDir>
   ```
   Confirm output logs report `katex_done=True, katex_errors=0, leftover_tokens=0`.
3. Remind the learner of the module's **Exit Gate** hands-on task before moving to the next module.

---

## Common Mistakes to Avoid
1. **Default LLM Brevity Bias**: Summarizing a complex mechanism in 3 bullet points instead of walking through classical baselines, physical bottlenecks, step-by-step derivations, and concrete worked numbers.
2. **Tall Vertical Mermaid Diagrams**: Using 15-node `flowchart TD` blocks for architectures, which stretch across PDF pages unreadably. Always use `tools/diagram_kit.py`.
3. **Uncompiled Math in Tables or Figures**: Wrapping `$W_Q$` in backticks `` `W_Q` `` inside tables, leaving bare `|` inside table math, or writing plain ASCII `d_k` inside matplotlib labels.
4. **Skipping the Golden Sample Gate**: Generating 20 chapters before the learner has validated the style on Chapter 1–2.
5. **Passive Textbook Hoarding**: Generating all modules before the learner has run a single lab or solved the self-check exercises.

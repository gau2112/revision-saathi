---
name: revision-saathi
description: Turn ANY long book or document (PDF with or without bookmarks, Word .docx, EPUB, Markdown/text) into a study kit the owner can learn end to end without reading every page, one chapter at a time. Technical books get walkthroughs, ELI5, hands-on runnable code, real-world examples, trade-offs, Anki cards, quizzes, exercises, a quick-revision sheet and interview questions. Policy documents (RFPs, tenders, scheme guidelines, concept notes, Acts) add clauses, risks, open questions and a checklist. Reports and papers add claims, key numbers and a critique. Delivered as an offline HTML study app, an Anki deck, a print sheet and (public books only) GitHub Pages at gau2112.github.io/revision-saathi. Private work documents never leave the PC. Includes a mock interviewer ("interview me on chapter N"). Use for "revise/study this book/document", "make a revision kit", "next chapter", "flashcards for this", "quiz me / interview me on chapter N", "my-revision-saathi", or when a file is dropped in F:\newVentures\bookrevision, even if the skill is not named.
---

# revision-saathi: any book or document → expertise, one chapter at a time

Repo: `F:\newVentures\revision-saathi` (public GitHub repo gau2112/revision-saathi; Pages served from `docs/`). Drop files into `F:\newVentures\bookrevision\`.
One command does all the routine work: `python F:\newVentures\revision-saathi\rs.py new|next|finish|status`. Scripts only; the AI does just the chapter writing.

**Hard rules**
- One chapter per run, one agent at a time. The PC has limited memory and CPU. No parallel agents, no workflows.
- Work or confidential documents (RFPs, ministry notes, client files, anything from a work project folder) are always `--private`. If unsure, ask once and default to private. Private books are git-ignored and built locally only. `rs.py` refuses to publish them.
- The owner's work projects are inspiration only. Never name them in public content (the git-ignored `.private-names` lists the banned names, and validate.py plus rs.py enforce it).

## 1. New book or document
1. `python rs.py new "<file>" [--private] [--mode technical|policy|report] [--title "..."] [--slug short-name]`
   - It prints the chapter list, the mode guess and the source (bookmarks, font sizes, heading styles, epub spine).
   - Scanned PDFs are refused. Suggest OCR (ocrmypdf) first. `.doc`/`.pptx`: convert with doc2pdf first.
   - Short documents: add `--target-words 3000` so units are not too big.
2. Show the owner the chapter list and mode in a few lines, and fix them if wrong (re-run with `--mode`/`--slug`). Ask the learner goal once if it isn't obvious, and edit the "Learner goal" line in `books/<slug>/PROGRESS.md`.

## 2. Next chapter (repeat on "next chapter" / "do chapter N" / "keep going")
1. `python rs.py next <slug>` prints the agent prompt (also saved as `books/<slug>/next_prompt.txt`).
2. Launch ONE `revision-writer` agent (model: sonnet) with that prompt, in the background. If the type isn't loaded, use `general-purpose` (sonnet) and tell it to follow `agents/revision-writer.md`.
3. When it reports back: `python rs.py finish <slug> <chNN>`. This validates (and runs the hands-on code after the static safety checks), builds, updates progress and the site index, leak-checks, commits and pushes (public books only).
   - If validation fails, fix the JSON with small edits and run finish again. Spot-check 3 cards and 2 quiz answers it prints against the chapter text (grep `books/<slug>/text/chNN.md`).
   - If the permission check blocks `git push`, ask the owner to run `! git push` (the owner has authorised pushes to this repo).
4. Tell the owner in 3-5 lines: what the chapter covers, one hands-on or scenario to try, and the progress count. If they said "keep going", launch the next chapter straight away.
5. When a book is finished, WhatsApp the link with the whatsapp-send skill if the owner asked.

Every pack has real-world thinking sections (owner, 29 Nov 2026): `scenarios` (a real problem, 2-4 approaches real teams use, a recommendation and follow-ups; Practise → Scenarios), `field_notes` (real incidents and production lessons; Learn → From the field), `qa` (basic/deeper/senior revision Q&A; Revise → Q&A; senior Q&A also goes on the print sheet) and `more_examples` on walkthrough steps. For packs written before these existed: `python rs.py enrich <slug> <chNN>` prints an enrich prompt → ONE revision-writer agent → `rs.py finish <slug> <chNN>`. Same one-at-a-time rule.

**Model choice:** Sonnet by default. Opus for the hardest units (consensus, distributed transactions and the like) and for review passes, when the owner agrees; it costs about 1.5x the tokens and 2x the time of Sonnet.

## 3. Study help in chat
- **"interview me on chapter N"**: launch ONE `revision-interviewer` agent (sonnet) with the pack path, or run it inline. It asks one open design or scenario question, pushes back 3-4 times, scores 1-5 on accuracy, trade-offs and clarity, names the weak spots, and appends a line to PROGRESS.md (`interview chNN: score, weak spots`).
- "quiz me on chapter N": 5 questions from the pack, one at a time.
- "explain X": the pack first, then grep the chapter text. Cite the page.
- "status": `python rs.py status`.

## App and design (one template for every book)
- The UI lives in `engine/app_template.html` (HTML/CSS/JS). `build.py` fills in the book data and the embedded Inter font (`engine/fonts/`), and for public books writes the installable-app files (`manifest.webmanifest`, `sw.js`, `icon.svg`).
- **Phone** (main use): one column. Learn / Practise / Revise groups. A Today panel with Continue, cards due, streak and % done. A daily new-card limit (default 20, set in ⚙).
- **Laptop** (1024px and wider): a collapsible sticky sidebar (☰ in the header, the `[` key, or "⟨ Hide"; the choice is remembered). Parts are foldable (the current part opens by default) and the current chapter's steps can be hidden. Text and headings scale smoothly with screen width (about 17px at 1024px up to 20px at 1920px+). The reading area widens when the sidebar is hidden. Two-column chapter grid. Keys: ← → in the walkthrough; Space and 1-4 in cards.
- **Progress** lives in the browser. ⚙ gives a backup file or code to move it between phone and laptop. "Add to Home screen" installs it as an offline app.
- After ANY change to the template or build.py: `python rs.py rebuild -m "what changed"`. This re-renders every book and commits and pushes the public ones. Before publishing, check: `node --check` on the extracted `<script>`, and a headless-Edge screenshot at 1440px and 500px (run each screenshot on its own with a 90 s timeout; a loop of them fails silently).
- Style rules for the template: Inter only; small uppercase `.lbl` section labels, not inline bold; takeaway in green `.rem`; traps in amber `.pit`; light and dark tokens in `:root`; no external requests (it must work offline).

## Outputs
- Local app (everything, works offline): `books/<slug>/site/revision.html`. Also `anki.apkg` and `quick-revision.html` there.
- Public: `https://gau2112.github.io/revision-saathi/<slug>/` (public books only; noindex).
- Engine files: `engine/ingest.py` (any format → chapters), `validate.py`, `build.py`. Schema and modes: `references/schema.md`.

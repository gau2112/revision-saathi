---
name: revision-saathi
description: Turn a long book (PDF with bookmarks) into a study kit the owner can learn end to end without reading every page. Per chapter it makes a concept walkthrough, ELI5, hands-on runnable code, real-world examples from several angles (India public platforms, global tech, large government portals, everyday life, failure stories), trade-offs, key terms, Anki cards with spaced repetition, exercises, a quiz, a quick-revision sheet and interview questions. Delivered as an offline HTML study app, a print sheet, an Anki deck and a GitHub Pages copy (repo gau2112/revision-saathi). Scripts do the routine work; one Sonnet agent writes one chapter at a time. Use for "help me study/revise this book", "next chapter", "make flashcards/Anki for this book", "quiz me on chapter N", "explain X from the book", "my-revision-saathi", or when a book PDF is dropped in F:\newVentures\bookrevision, even if the skill is not named.
---

# revision-saathi: know a book end to end, one chapter at a time

- Repo, and the source of truth: `F:\newVentures\revision-saathi` (public GitHub repo `gau2112/revision-saathi`, with Pages served from `docs/`). It holds `engine/` (extract.py, validate.py, build.py), `references/schema.md`, `skill/`, `agents/`, `books/<slug>/` and `docs/` (the GitHub Pages site).
- Book PDFs stay in `F:\newVentures\bookrevision\`. They are never committed.
- Book work folder: `books/<slug>/`, holding `manifest.json`, `PROGRESS.md`, `content/chNN.json` (committed), plus `text/`, `site/`, `private/` and `case-brief.md`, which are git-ignored.
- After editing the skill or agent here, copy them into the repo (`skill/SKILL.md`, `agents/revision-writer.md`). `install.ps1` does the reverse.

**Hard rule: one chapter per run, one agent at a time.** The PC has limited memory and CPU. Never run writer agents in parallel, and never use a workflow.

## A. New book (once)

1. `python engine\extract.py "<pdf>" books\<slug>` prints the chapters with pages and words. Use `--chapter-regex` if the chapter list is wrong. A PDF without bookmarks or a text layer is not supported yet.
2. Glance at one `text/chNN.md` to check it is clean. Create `PROGRESS.md` (one line per chapter, status todo, plus the learner's goal).
3. Inspiration for "Large government portal" examples: copy `books/ddia/case-brief.md` (git-ignored). It is a generic brief of large-portal problems, inspired by the owner's work but never naming the project. Names that must never appear are listed in the git-ignored `.private-names`, and validate.py enforces this.

## B. One chapter (when the owner asks: "next chapter", "do chapter 5")

1. Launch **one** `revision-writer` agent (model: sonnet). Give it the chapter text path, the output `content/chNN.json`, the schema path, the book name, the learner goal (from PROGRESS.md) and `case-brief.md` for the government-portal examples. If that agent type is not loaded, use `general-purpose` (sonnet) and tell it to follow `agents/revision-writer.md`.
2. `python engine\validate.py books\<slug> --only chNN --run-code`. Fix ERRORs with small JSON edits, and rephrase anything flagged as copied. Hands-on code must pass the static checks before it runs. Read each program once yourself before the first `--run-code`.
3. Spot-check: read the quiz `why`s and 5 random card backs against the chapter text (grep). Fix anything wrong.
4. Build: `python engine\build.py books\<slug> --name "<Book name>" --public docs\<slug>`. This makes the local app (`books/<slug>/site/revision.html`, plus the Anki deck and print sheet) and the GitHub Pages copy in `docs/` (noindex).
5. Update PROGRESS.md and `docs/index.html` (the list of books). Commit: `git add -A; git commit -m "<slug>: chNN pack"`. Before committing, grep the staged files for the `.private-names` terms. Push with `git push`. If the permission check blocks the push, ask the owner to run `! git push`.
6. Tell the owner: the counts, the 3 big ideas, one hands-on to try, the local path and https://gau2112.github.io/revision-saathi/. Offer to WhatsApp `site/revision.html` (whatsapp-send). It works offline, and progress is saved per browser.

## C. Study help in chat

- "quiz me on chapter N": 5 questions from the pack, one at a time, with feedback, then what to review.
- "explain X": answer from the pack first, then grep `text/chNN.md`. Cite the page and link to the owner's project hook if one fits.
- "what today": from PROGRESS.md, suggest one walkthrough (~25 min), one hands-on, and the card review (~10 min).

## Rules

- Personal study use. Packs are in the writer's own words (validate.py flags copying). Never commit the PDF or the extracted text.
- The owner's project is inspiration only: never name it, never use its code or internal numbers. The repo is public.
- Hands-on code is fresh, uses the standard library only, works offline and is safe. validate.py blocks network, subprocess and delete calls.
- Scripts first. Never use a model for extraction, validation, building or publishing.

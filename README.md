# revision-saathi

Turn a long technical book into a study kit, one chapter at a time. Each chapter gets a concept walkthrough, an ELI5 explanation, hands-on code, real-world examples, links to my own project, Anki cards with spaced repetition, exercises, a quiz and a quick-revision sheet.

- `engine/extract.py`: splits the book PDF into chapter text using its bookmarks (no model)
- `agents/revision-writer.md`: one Sonnet agent writes one chapter pack (`books/<slug>/content/chNN.json`)
- `engine/validate.py`: checks schema, pages, copying and hands-on code safety (no model; `--run-code` runs the samples)
- `engine/build.py`: builds the offline study app, the print sheet and the Anki deck (no model); `--public docs/<slug>` writes the GitHub Pages copy without the private project links
- `skill/SKILL.md`: the Claude Code skill (install: `./install.ps1`)

Not in git: the book PDF, the extracted chapter text, the private project brief, and local builds (see `.gitignore`).

Books: `books/ddia`: Designing Data-Intensive Applications (early release, 11 chapters).

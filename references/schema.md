# Chapter study pack: `content/chNN.json`

One JSON file per chapter, UTF-8. Everything is in the writer's **own words**. Never copy a sentence from the book: no run of more than 12 words copied (validate.py flags it). Every item carries `page`, the PDF page number shown as `[p. N]` in the chapter text.

```json
{
  "id": "ch01",
  "title": "Reliable, Scalable and Maintainable Applications",
  "pages": [23, 46],
  "minutes": 25,                      // honest time to study this pack (not to read the chapter)
  "big_idea": "2-3 sentences: the one thing to remember from this chapter.",
  "why_it_matters": "2-3 sentences: where this shows up in real systems or design interviews.",
  "eli5": "3-5 sentences using an everyday analogy (shop, railway, post office...).",
  "walkthrough": [                    // 5-14 concept steps in the chapter's order; the core of the pack
    {
      "concept": "Describing load",        // ≤ 7 words: shown in the laptop sidebar and step dots
      "section": "Scalability",
      "page": 31,
      "explain": "80-160 words, plain English, explains the idea and the WHY behind it.",
      "example": "1-3 sentences: a concrete example (the book's, or a fresh one).",
      "more_examples": ["optional, 1-2 extra examples from a different angle (another industry, a failure, an everyday case), 1-2 sentences each"],
      "diagram": "optional ASCII diagram, max 12 lines x 60 chars; use \\n for new lines",
      "pitfall": "1 sentence: the common misunderstanding or trap.",
      "remember": "≤ 15 words, one complete sentence: shown FIRST as the green takeaway above the explanation."
    }
  ],
  "tradeoffs": [                      // 1-4 comparisons the chapter makes
    { "topic": "Fan-out on write vs on read", "page": 32,
      "options": [ { "name": "...", "good": "...", "bad": "...", "use_when": "..." } ] }
  ],
  "terms": [ { "term": "p99 latency", "meaning": "≤ 25 words", "page": 35 } ],   // 8-25
  "cards": [                          // 20-45 Anki cards; atomic: one fact or idea per card
    { "type": "basic", "front": "question", "back": "short answer (≤ 40 words)", "page": 35, "tag": "latency" },
    { "type": "cloze", "text": "Response time is best described by {{c1::percentiles}}, not the mean.", "extra": "optional", "page": 35, "tag": "latency" }
  ],
  "exercises": [                      // 6-10, mixed levels
    { "level": "recall|apply|design", "q": "...", "hint": "...", "answer": "model answer, 40-150 words", "page": 31 }
  ],
  "quiz": [                           // 8-12 multiple choice; exactly one correct; plausible distractors
    { "q": "...", "options": ["a","b","c","d"], "answer": 2, "why": "1-2 sentences", "page": 35 }
  ],
  "quick_revision": ["12-20 bullets, each ≤ 22 words, the chapter on one page"],
  "handson": [                       // 1-3 small programs that make the idea tangible
    { "title": "See tail latency with percentiles", "concept": "Describing performance", "page": 33,
      "goal": "1 sentence: what you will learn by running it",
      "lang": "python",
      "code": "≤ 45 lines, Python standard library only (sqlite3, json, threading, random, time, hashlib, bisect, heapq, statistics, collections...). Runs as-is, offline, no network, no files outside its own temp folder, finishes in < 10 s. Fresh code written for this pack.",
      "run": "python handson.py",
      "expect": "what the output shows and why",
      "try_next": "one change to try and what to watch" }
  ],
  "real_world": [                     // 5-8 examples from at least 4 dimensions
    { "dimension": "India public platform | Global tech | Large government portal | Everyday life | Failure story",
      "system": "IRCTC Tatkal booking", "concept": "Describing load", "page": 31,
      "how": "1-3 sentences; publicly known facts, or '(illustrative)' when it is a reasonable sketch",
      "lesson": "≤ 20 words: what to take away" }
  ],
  "scenarios": [                     // 3-5 real-world problems solved several ways (the "how would you solve this?" drill)
    { "title": "≤ 8 words, e.g. 'Seat booking during a flash sale'", "concept": "the chapter idea it exercises", "page": 31,
      "situation": "2-4 sentences: a concrete real-world setting with numbers (users, data size, latency, failure)",
      "question": "the problem to solve, phrased as a design or interview question",
      "approaches": [                // 2-4 genuinely different ways real teams solve it
        { "name": "≤ 6 words", "how": "40-90 words: how it works for THIS situation",
          "pros": "≤ 30 words", "cons": "≤ 30 words",
          "seen_in": "real systems or products that use it (publicly known), or '(illustrative)'" } ],
      "recommended": "40-120 words: which approach (or mix) fits this situation and why; what would change the choice",
      "follow_ups": [ { "q": "a follow-up an interviewer or reviewer would ask", "a": "30-80 words" } ] }   // 1-3
  ],
  "field_notes": [                   // 3-5 real-world experience: incidents, migrations, production lessons
    { "title": "≤ 10 words", "concept": "chapter idea", "page": 33,
      "source": "public postmortem / well-known incident / common production pattern (illustrative)",
      "what_happened": "2-4 sentences: the symptom as operators saw it",
      "why": "2-3 sentences: the root cause, in the chapter's terms",
      "fix": "1-3 sentences: what was done, or what prevents it",
      "lesson": "≤ 20 words: the practical takeaway" }
  ],
  "qa": [                            // 15-30 revision Q&A: short question, crisp spoken-style answer
    { "level": "basic|deeper|senior", "q": "...", "a": "25-90 words, the answer you would say aloud", "page": 35 }
  ],
  "connections": ["1-5 links to other chapters: 'Ch 5 Replication: ...'"],
  "interview": [ { "q": "a system-design or interview question this chapter prepares you for", "points": ["3-6 key points"] } ]
}
```

## Quality bar

- Explain like a senior engineer to a smart non-specialist: plain words first, jargon after it is explained.
- Cards test understanding, not trivia (no "on which page", no author names unless the idea is named after them).
- A good mix of cards: definitions, "why", "what happens if", contrasts ("X vs Y"), numbers that matter.
- Quiz distractors are real misconceptions, not silly options.
- Exercises: at least 2 "design" questions that make the learner apply the chapter to a new system (e.g. a payments ledger, a railway booking system, a news feed).
- Nothing that is not supported by the chapter, except clearly marked fresh examples.
- Scenarios are the heart of "real-world thinking": pick problems a practitioner actually meets (booking rush, payments ledger, search index, OTP service, analytics, multi-region app...). Each must show 2-4 approaches that real teams genuinely use, with honest pros and cons, then a recommendation that depends on the situation's numbers. At least one scenario should be a "Large government portal" setting (generic, see below).
- Field notes are real experience: prefer well-known public incidents and postmortems (described from public facts, no blame); otherwise common production patterns marked '(illustrative)'. Never invent a named company's incident.
- Q&A: about one third each of basic, deeper and senior. Answers are what you would say aloud in 30-60 seconds; no "see page X".
- More examples: give 3-6 walkthrough steps a `more_examples` entry so each key idea is seen from 2-3 angles.
- Hands-on code is written fresh for learning (never copied from the book or from the learner's project code). It must be safe to run: no network, no deleting files, no installs.
- "Large government portal" examples take inspiration from `case-brief.md` but stay generic: never name a real project, mission, organisation or vendor; round illustrative numbers only.

## Modes (from `manifest.json` -> `mode`)

The common core is required in every mode: big_idea, why_it_matters, eli5, walkthrough, terms, cards, exercises, quiz, quick_revision, connections, interview. Counts scale with chapter length: for a short unit (under ~4,000 words), about half the usual counts is right.

**technical** (books on software, data, engineering): everything above. `handson` holds 1-3 safe stdlib-Python programs. `real_world` has 5-8 items across at least 4 dimensions. `scenarios` 3-5, `field_notes` 3-5, `qa` 15-30.

In **policy** and **report** modes, `scenarios` (2-4: realistic cases, e.g. "a bidder offers X"), `field_notes` (2-4: precedents and lessons from comparable schemes or studies) and `qa` (12-25) are also expected.

**policy** (RFPs, tenders, scheme guidelines, concept notes, Acts, SOPs): `handson` stays empty and these are added:
```json
"clauses":     [ { "ref": "Clause 4.2 / Section 3 / Annexure B", "says": "plain-words summary", "means": "what it means in practice", "watch_out": "trap, dependency or ambiguity", "page": 12 } ],   // 5-15
"risks":       [ { "risk": "...", "impact": "...", "mitigation": "...", "page": 14 } ],     // 3-8
"ambiguities": [ { "issue": "what is unclear or missing", "question": "the exact question to raise (pre-bid query, file note, meeting)", "page": 9 } ],   // 2-8
"checklist":   [ "compliance or readiness item a reviewer must tick" ]                            // 5-15
```
Exercises use realistic scenarios ("A bidder offers X; is it eligible under clause Y?"). `real_world` (3-6) gives comparable schemes or precedents in India or abroad, marked '(illustrative)' if unsure.

**report** (research papers, studies, white papers, audit reports): `handson` stays empty and these are added:
```json
"claims":   [ { "claim": "...", "evidence": "what supports it in the document", "strength": "strong|moderate|weak", "page": 7 } ],   // 4-12
"numbers":  [ { "figure": "Rs 2,400 crore / 37% / 2019-24", "meaning": "what it measures and why it matters", "page": 5 } ],  // 3-15
"critique": [ "a limitation, gap, bias or open question a sharp reader would raise" ]   // 3-8
```

For virtual pages (`page_kind: virtual`, used by DOCX/EPUB/MD), `page` is the `[p. N]` marker number, shown as "loc." in the app.
Private documents (`manifest.private: true`) are built only locally and are never published or committed.

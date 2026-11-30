# Writing helpful file introductions

**Purpose:** Make a source file understandable before a reader has to trace every function.
**Status:** Applied across meaningful handwritten application code, tests, scripts, stylesheets,
and comment-capable configuration. Maintain it for new files and responsibility changes.
The rule is also recorded in [AGENTS.md](../../AGENTS.md).

Start a meaningful module with two short explanations:

1. **Plain language:** What job does this file do for a reader or the application? Explain unusual
   terms in ordinary words and say where this file fits in the flow.
2. **Technical role:** Name the important interfaces, data structures, boundaries, and constraints
   that a programmer needs to know. Explain why they matter instead of listing jargon.

Usually five to twelve lines are enough. The header is a map, not a transcript of every function.
Use accurate language: checking that a citation identifies an existing passage does not prove
that every sentence in the answer is supported by that passage. Keep explanations synchronized
when the responsibility changes, and preserve useful existing comments and the owner's notes.

## Python

Use a module docstring before imports (and before `from __future__ import ...`):

```python
"""Prepare the source references shown beside a public answer.

Plain language:
    Help readers find the relevant pages in a named edition of the book while
    limiting how much private manuscript text is sent to their browser.

Technical role:
    Validate edition-locator metadata, build public source payloads, and enforce
    bounded excerpts and extended-verbatim-overlap checks.
"""
```

A module docstring is Python's standard place for a file-level explanation. It is readable in
the source and available to documentation/help tools as the module's `__doc__`.

## TypeScript and React

Use a leading block comment. Explain both the visible job and the code-level role:

```typescript
/**
 * Plain language: Send the reader's question to the server and bring its reply
 * back to the browser interface.
 *
 * Technical role: Provide typed HTTP request functions, JSON serialization,
 * response/error handling, and progressive-response parsing for the backend API.
 */
```

## Tests, tools, styles, and configuration

Use the same two explanations for these files, tailored to the work they do:

- Tests explain which behavior they protect and how they exercise it: synthetic inputs,
  local files, fake provider responses, or an explicitly opt-in live check.
- Scripts explain the operation and its inputs/outputs, including whether running it can
  write files or contact a provider. Historical evaluation tools identify their historical
  role; their presence is not permission to rerun a sealed experiment.
- Stylesheets explain which visual area they own and how their selectors or theme variables
  fit with other styles. Use a block comment.
- TOML, YAML, requirements files, and Git configuration use `#` comments. The HTML entry
  uses an HTML comment after its doctype. Preserve required file preambles and license notices.

Keep useful implementation notes in the same introduction rather than adding a second
competing header. Python tools that use `__doc__` for argparse descriptions will also display
the introduction in CLI help; changing that description must not change command behavior.

## Deliberate exceptions

Leave empty package markers, generated files, JSON, and lockfiles alone. JSON has no standard
comment syntax. Canonical model prompts, sealed artifacts, fixtures, historical reports, and
locked contracts retain their contents; do not rewrite them to match a source-comment style.
Ordinary Markdown guides use their existing purpose/status headings instead. A source
explanation describes checked-out code, not unverified production state.

Keep introductions short enough to orient a reader. Existing paired explanations do not
need identical wording or length, and every small function does not need its own two-part
comment. Check accuracy when changing a file, and keep executable code and prompt/schema
strings unchanged during an introduction-only pass.

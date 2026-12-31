# Equations and Obsidian formatting (shared)

Shared by the `notebook` and `wiki` skills. The user reads pages in Obsidian, which renders LaTeX with MathJax in `$…$` (inline) and `$$…$$` (display). These rules keep equations exact, traceable and renderable.

## Rules

1. **Never retype an equation that exists in a LaTeX source.** Copy it with `sed -n 'N,Mp' <file>.tex` and paste the output, so that the equation is byte for byte what the source says.
2. **Cite every copied equation** on the line below it:

   ```markdown
   > Source: `sources/arxiv/smith2024entropy/main.tex` lines 212–214 (arXiv:2407.13820v2, eq. 3)
   ```

   The path is relative to the agents folder: `sources/arxiv/<key>/` for a paper from arXiv, `sources/private/<key>/` for one that cannot be downloaded again. Give the file, the line numbers, and the arXiv version, because versions can differ from each other and from the published paper.
3. **Custom macros.** Papers define their own commands (`\newcommand`, `\def`, `\DeclareMathOperator`), which MathJax cannot render. When a copied equation uses one:
   - keep the exact copy, inside the `> Source:` callout or a collapsed callout (`> [!quote]- Exact source`);
   - give the rendered version as the display equation, with each macro expanded to standard LaTeX;
   - say which macros were expanded and how: `Macros expanded: \Tr → \operatorname{Tr}, \ket{x} → |x\rangle`.

   Expanding a macro is the only change allowed. The check scripts warn about macros that will not render.
4. **Sources that exist only as PDFs.** An equation retyped from a PDF is a transcription and is marked as such:

   ```markdown
   > Source: `sources/private/moore1956gedanken/paper.pdf` p. 145 (printed), Theorem 6. Transcribed by an AI agent, checked against the page image.
   ```

   Render the page with `pdftoppm` and compare before marking it checked. If it has not been compared, write "not yet checked against the page image".
5. **Display and inline maths.** Always `$$…$$` for display and `$…$` for inline. Never ```` ```latex ```` or ```` ```math ```` fences, which Obsidian does not render.
6. **Numbering.** Number equations that are referred to with `\tag{N}`. On a page that belongs to a sequence (a calculation in parts, or a subpage), use hierarchical numbers such as `\tag{2.3}`, or a prefix such as `\tag{C3}`, so that references across pages are unambiguous.
7. **Write to files.** Anything with more than a line of LaTeX goes in a page, not only in the conversation, because MathJax does not render in the terminal.
8. **Notation that differs from ours.** A copied equation keeps the source's notation. If that differs from the notation the page works in (the wiki's global conventions, or the project's), say how it maps, in one line next to the quote: `Notation: in (moore1956gedankenexperiments) $n$ is the number of states; we write $|Q|$.` There is no central dictionary of sources' notation; a source quoted on many pages gets a reading note that holds one.

## Obsidian specifics

- Links: `[[file name]]`, `[[file name|shown text]]`, `[[file name#Heading]]`. Inside a table, escape the bar: `[[file name\|shown text]]`.
- Callouts: `> [!note]`, `> [!question]`, `> [!todo]`, `> [!quote]`; add `-` after the type to make one collapsed (`> [!quote]-`).
- Frontmatter is YAML between `---` lines at the very top; Obsidian shows it as the page's properties.
- File names must be unique across the vault, because Obsidian resolves links by name alone.

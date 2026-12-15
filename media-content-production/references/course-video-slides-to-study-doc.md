# Course video + slides → study document workflow

Use when the user wants a public course summarized into a readable study guide, especially when they cannot watch videos and want the result written into a productivity doc such as Feishu/Lark.

## Retrieval order

1. Prefer official course sources first:
   - Course homepage / OCW page.
   - Official schedule data, including GitHub `_data/*.yml` or static site source when available.
   - Official slides / PDFs.
   - Official YouTube links from the schedule.
2. Fetch transcripts only when available; do not claim complete transcript coverage if YouTube blocks or only some videos succeed.
3. If transcript retrieval is incomplete, fall back to slides and clearly label the basis as “official schedule + slides + available transcripts”.
4. Preserve source URLs in the final document: course page, schedule/source repo, video URLs, slide URLs.

## Practical commands/patterns

- Use `youtube-transcript-api` via `uvx` to avoid changing the user’s Python environment:
  ```bash
  uvx --with youtube-transcript-api --with pyyaml python fetch_transcripts.py
  ```
- Parse a course schedule from a GitHub-backed static site when possible:
  ```python
  import yaml, urllib.request
  raw = urllib.request.urlopen('https://raw.githubusercontent.com/ORG/REPO/main/_data/lectures.yml').read().decode()
  lectures = yaml.safe_load(raw)
  ```
- Download official PDFs and extract text with `pypdf` when transcripts are missing or blocked:
  ```bash
  uvx --with pypdf python extract_slides.py
  ```

## Output structure for Feishu/Lark study docs

Append or create structured XML rather than long plain text:

- A front-loaded callout explaining evidence coverage.
- A mermaid/whiteboard course map.
- A table: lecture → one-sentence summary → transferable skill.
- Per-lecture subsections using bullets/tables/callouts:
  - What it covers.
  - Why it matters.
  - How to apply it.
  - A small exercise or artifact.
- A source index table with video and slide URLs.
- A final “source and processing notes” section stating which materials were used and any transcript gaps.

## Pitfalls

- Do not invent unavailable transcript details. If only some transcripts were fetched, say “部分可获取的视频字幕 + 全部官方 slides”.
- Do not overwrite an existing user document unless explicitly requested; append or block-insert new sections.
- When appending large XML to Feishu/Lark, write the XML to a local file and pass `--content @relative_file.xml` from the file’s directory to avoid shell argument limits.
- After updating, verify with `docs +fetch --scope outline --max-depth 2` that the new sections appear.

# Multi-page HTML course index

Use this pattern when a course already contains multiple standalone lesson pages and the user asks for a detailed HTML index rather than a PDF or a plain link list.

## Information architecture

1. Parse every lesson page in filename order.
2. Extract the page title plus all `h1`–`h3` headings; do not manually retype the detailed outline when it can be derived from source HTML.
3. Group lessons into 3–5 conceptual learning phases, not merely a flat numbered list.
4. For every lesson card include:
   - lesson number and title;
   - concise purpose statement;
   - estimated study time;
   - 2–4 concrete learning outcomes;
   - direct lesson link;
   - expandable complete outline with topic count.
5. Add cross-course navigation:
   - recommended linear path;
   - “find a lesson by problem” shortcuts;
   - keyword search across titles, summaries, outcomes, and extracted headings;
   - phase filters;
   - optional local-only completion tracking.
6. Keep the index self-contained by embedding its CSS and JavaScript. Relative links may still target lesson/reference files in the course directory.

## Delivery formats

- Update the canonical `index.html`.
- Also create a human-readable attachment name such as `课程名-详细索引.html` when the channel exposes files directly.
- If the index must navigate after download, deliver a folder/archive containing only the required HTML/assets and preserve relative paths. Do not silently include obsolete PDFs or research files.
- If only the standalone index is delivered, ensure its summaries and expandable outlines remain useful even when relative lesson links are unavailable outside the original directory.

## Verification

Verify the artifact rather than only inspecting source:

1. Assert the expected lesson count.
2. Enumerate all local `href` targets and fail on missing paths.
3. Open the index in a browser and confirm title, phase sections, cards, and responsive layout render.
4. Search for a topic that should match exactly one lesson and inspect the visible result set.
5. Open at least one lesson through the index.
6. Check browser console and uncaught JavaScript errors.
7. Confirm any delivered package contains the intended file types and excludes unwanted formats.

## Pitfalls

- A plain ordered list is not a detailed course index.
- External CSS makes a directly attached index fragile; embed index styles for portability.
- Search must index detailed headings, not only visible lesson titles.
- A local link existing on the authoring machine does not prove it will resolve from a chat attachment; distinguish standalone readability from bundle navigation.
- Do not claim a package or upload succeeded without listing/read-back verification.
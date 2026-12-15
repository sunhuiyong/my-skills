# Chat-ready standalone HTML

Use this checklist when delivering an HTML lesson, report, dashboard, or article through Feishu/Lark or another chat channel.

## Deliverable contract

- The `.html` file is the primary artifact.
- CSS is embedded in a `<style>` element.
- The page remains readable when copied out of its project directory.
- External authoritative hyperlinks may remain external; local assets must not be required for rendering.
- If the user requests HTML only, no alternate PDF/image artifact is generated without renewed permission.

## Build pattern

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>...</title>
  <style>
    /* all required presentation styles */
    pre { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; }
    @media (max-width: 720px) { /* compact mobile layout */ }
  </style>
</head>
<body>...</body>
</html>
```

Prefer system fonts so the recipient does not need a font download. Escape protocol examples correctly inside HTML (`&amp;`, `&lt;`, `&gt;`).

## Verification

1. Open the exact final file path rather than a source template.
2. Confirm one `<h1>`, expected section count, non-empty body, and one embedded stylesheet.
3. Visually inspect desktop-width rendering, especially long SQL, protocol messages, ASCII diagrams, and wide tables.
4. Ensure `<pre>` blocks scroll instead of forcing the whole page wider.
5. Resolve every relative local link against the attachment's original directory and report broken links; do not let navigation failures block the standalone content.
6. Verify the file exists and has non-zero size before attaching it.
7. Send the artifact through the current chat's native attachment syntax (for Feishu delivery in Hermes, `MEDIA:/absolute/path/file.html`).

## Pitfalls

- A page that links `../assets/course.css` looks correct locally but loses styling when only the HTML file is uploaded.
- Generating a PDF “for convenience” violates an explicit HTML-only request and creates unwanted clutter.
- Browser success does not prove portability if the browser can still access adjacent project assets.
- Do not claim Feishu will render HTML inline; client security policies vary. Claim only what was verified: the uploaded file is self-contained and openable.
- A standalone attachment can keep relative previous/next links, but they are optional navigation. The lesson itself must not require them.

---
name: creative-artifact-production
description: "Use when producing visual or browser-based creative artifacts: diagrams, mockups, design-system HTML, p5.js sketches, ASCII art/video, Manim animations, ComfyUI workflows, Excalidraw, infographics, TouchDesigner, or specialized creative assets."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [creative, design, visualization, diagrams, animation, html, generative-art]
    related_skills: []
---

# Creative Artifact Production

## Overview

This is the umbrella playbook for creating visual artifacts and creative media from prompts, documents, code, or data. Treat the user request as a deliverable request, not a vague brainstorming prompt: choose the right artifact class, produce files or runnable output, and verify the result.

## When to Use

Use this when the task is primarily creative or visual:

- Architecture/cloud/infrastructure diagrams, Excalidraw-style hand-drawn diagrams, or SVG/HTML diagrams.
- One-off HTML artifacts, landing pages, decks, prototypes, style-system mockups, and throwaway sketches.
- p5.js, Manim, TouchDesigner, ComfyUI, ASCII art, ASCII video, pixel/infographic/comic-style outputs.
- Humanizing generated prose or applying a specific visual/writing style.

Do not use this for production app implementation unless the creative artifact is the explicit deliverable.

## Route by Artifact Class

### Diagrams and visual explanations

- Prefer a single self-contained HTML/SVG artifact when the user needs something shareable or reviewable.
- Use hand-drawn Excalidraw JSON when the desired feel is whiteboard/rough sketch.
- For architecture diagrams, include labeled components, data/control-flow arrows, trust boundaries, and short legends.

### Browser design artifacts

- For one-off pages, build an HTML file with embedded CSS and realistic content.
- For design-system mimicry, pick one system direction and apply consistent spacing, typography, palette, and interaction states.
- For quick exploration, produce 2–3 variants rather than over-polishing the first option.
- For multi-page courses or documentation sets, treat the index as an information-architecture artifact rather than a link dump: derive detailed outlines from source headings, group pages into conceptual phases, add problem-oriented navigation, and verify every local target.
- When an HTML index will be sent as a chat attachment, embed its own CSS/JavaScript so the index remains readable by itself. Clearly distinguish standalone readability from relative-link navigation, which requires preserving the surrounding folder structure.
- Follow `references/multi-page-course-index.md` for the reusable extraction, index design, delivery, and browser-verification workflow.

### Generative art and animation

- For p5.js, Manim, TouchDesigner, and ASCII video, start with a minimal runnable scene, then iterate on visual quality.
- Keep animation parameters explicit: duration, resolution, frame rate, palette, camera/motion rules.
- Verify by rendering or opening the artifact when tools permit.

### Image and workflow generation

- For ComfyUI or image pipelines, preserve workflow integrity: node IDs, model requirements, and parameter substitution must be explicit.
- Separate reusable workflow templates from one-off prompts.

### Infographics and educational visuals

- Convert the source idea into a hierarchy first: thesis, sections, supporting facts, visual metaphors, and callouts.
- Use consistent layout and palette across related assets.

## Support References

Absorbed specialist skills are stored as `references/<old-skill>.md` plus any migrated package files under `references/<old-skill>/...`. Consult those when the request names a specific tool or style.

## Common Pitfalls

1. **Stopping at a description.** Creative requests need an artifact: HTML, SVG, image, video, JSON, or source code.
2. **Mixing styles.** Choose one visual language and carry it through typography, colors, spacing, and motion.
3. **Ignoring renderability.** Verify generated code/artifacts when possible and report the exact file path or media handle.
4. **Flattening templates.** Keep reusable templates and scripts with their source context so later agents can run them.

## Verification Checklist

- [ ] The artifact format matches the user's requested medium.
- [ ] The result is saved or delivered with a path/URL/media handle.
- [ ] Tool-specific dependencies and run commands are documented.
- [ ] Any migrated specialist guidance has intact references and support files.

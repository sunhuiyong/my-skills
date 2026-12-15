---
name: media-content-production
description: "Use when working with online or generated media: YouTube transcripts, GIF search/download, music prompts, audio feature visualizations, song generation services, and short-form media outputs."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [media, youtube, gif, audio, music, transcripts]
    related_skills: []
---

# Media Content Production

## Overview

This umbrella covers retrieval, transformation, and generation of lightweight media assets: transcripts, GIFs, audio analyses, music-generation prompts, and shareable social/media derivatives.

## When to Use

- Fetching or summarizing YouTube transcripts.
- Searching or downloading GIFs.
- Writing lyrics, music-generation prompts, or song structure notes.
- Generating or analyzing audio features such as spectrograms, mel/chroma/MFCC views.
- Turning source media into summaries, threads, blog drafts, or creative prompts.

## Workflow

1. Identify the media class and output target: transcript, GIF, prompt, audio visualization, or written derivative.
2. Prefer deterministic retrieval tools before generative rewriting.
3. Preserve provenance: source URL/query, timestamps, model/service tags, and generated file paths.
4. Verify downloads or generated outputs exist before reporting success.

### Public course → study document

When summarizing a public course for a user who cannot watch videos, use official course sources first (course site, schedule data, slides, official YouTube links), fetch transcripts when available, and fall back to slides without overstating transcript coverage. For a complete reusable pattern, see `references/course-video-slides-to-study-doc.md`.

## Specialist Notes

Migrated specialist playbooks live under `references/<old-skill>.md` with package files under `references/<old-skill>/...`.

## Common Pitfalls

- Do not invent unavailable transcripts or media metadata.
- Do not claim audio/video generation succeeded unless a file/URL exists.
- Keep licensing and attribution visible for downloaded media.

## Verification Checklist

- [ ] Source URLs/queries are recorded.
- [ ] Output files or URLs are verified.
- [ ] The final format matches the user's requested destination.

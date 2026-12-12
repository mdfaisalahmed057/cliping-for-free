---
name: layercut
description: >-
  Layercut short-form video editing style & compositing blueprint (inspired by OrionEdits Layercut).
  Use when designing or rendering talking-head vertical shorts with behind-subject typography,
  serif-italic accent captions, glass plates, background data graphics, and between-line 3D scenes.
---

# Layercut Video Editing Skill

Visual specification and workflow blueprint for **Layercut**-style short-form edits (from `https://orionedits.com/docs/skills/layercut/`).

## Visual Compositing Layers (Back to Front)

1. **Background Layer**:
   - Original background (or subtle darkened/blurred room plate).
   - **Graphics behind the speaker**: Charts, radar sweeps, turning globe, glowing waves rendered behind the foreground mask.
2. **Midground Typography Layer ("Word Behind Your Head")**:
   - Large metallic/silver, gold, or accent display word placed between the background and the foreground speaker cutout.
   - Changes per thought/clause, selected from the spoken transcript.
3. **Foreground Subject Cutout**:
   - Speaker segmented from the raw clip and composited in front of the midground word and background graphics.
4. **Foreground UI Overlays**:
   - **Captions with an accent**: Small clean line on top + key word large in **serif italic**, timed to voice and positioned **off the face**.
   - **Plates & Notifications**: Glass UI plates, notification cards, and typing search bars placed beside the speaker's head on the exact trigger words.
   - **Big Numbers & Titles**: Rolling counters, beat-synced titles, and options crossed out sequentially as spoken.
5. **Between-Line Cutaway Scenes**:
   - Dashboards, step lists, and 3D fly-overs of a page built from the video's own frames placed in pauses between spoken lines.

## Optional: Official OrionEdits MCP (Commercial)

The official `/orionedits-layercut` command comes from the **OrionEdits MCP** (~320 MB local binary, requires an OrionEdits Lifetime Google account):

- **Windows PowerShell installer**:
  ```powershell
  irm https://orionedits.com/install-mcp.ps1 | iex
  ```
- After approving in the browser and restarting Antigravity, invoke `/orionedits-layercut <path-to-clip>`.

# Reusable Explanation Prompt
Before starting, ask me for the source path to explain and the destination folder for generated files. Wait for both paths; do not guess. Then follow these instructions.
- Save all generated Markdown and .drawio files only in the destination folder. Create or update only explanation files for this task there. Do not create, edit, delete, rename, or move any other files, including source, configuration, or instruction files. If the destination would overwrite source files, stop and ask for a separate folder.
- Use progressive disclosure and keep it simple. Start with a bird's-eye view: purpose, main parts, and their connections. Avoid implementation details.
- Read only enough evidence for the current level. Use targeted reads; do not scan the whole source, repeat earlier exploration, or guess. Mark unknowns.
- Make explanations visual-first: use Markdown diagrams/flowcharts and matching editable .drawio files, following the existing applicable diagram and artifact instructions. Read those instructions; do not restate them. If unavailable, say so.
- Show only the current level. Create deeper views only when I select an area, then reveal exactly one level deeper within that area. Keep other areas closed.
- Keep prose under 100 words per response, excluding diagrams. Prefer short labels and plain English. Avoid jargon, code dumps, file inventories, and repeated summaries.
- End with 2-4 short choices for what to explore next, then wait. If I ask a specific question, answer only that question at the current depth.
- Reuse existing explanation artifacts; add only the requested view. Do not regenerate unchanged diagrams or repeat file contents in chat. Link the artifacts instead.
- Treat this as explanation-only: do not change the source or propose refactoring unless asked.
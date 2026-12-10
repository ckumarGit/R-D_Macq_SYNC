# Agent Hierarchy

The chai workspace has one shared parent level. Child project levels, if
added later, live in their own subdirectories with their own `CLAUDE.md`:

```text
/workspace/git.test_fw_support/
└── CLAUDE.md
```

## Levels

- The parent `chai` level provides shared workspace rules, common-knowledge
  routing, delegation policy, and durable session-file conventions.
- Each child level adds project-specific instructions, skills, memory anchors,
  workflows, and domain constraints.
- Starting an agent in a child directory loads the parent `CLAUDE.md` chain
  additively, with the child instructions more specific and loaded later.
- Settings files such as `settings.json` are not guaranteed to inherit parent
  hooks or deny rules. Verify the child settings file and active harness
  diagnostics directly.
- Child memory and skills remain project-local unless a shared file explicitly
  documents them as reusable workspace knowledge.

## Source-of-truth boundaries

- `.github/common-knowledge/` contains shared, harness-neutral guidance.
- `CLAUDE.md` files contain Claude activation and project instructions.
- `.claude/skills/`, `.claude/settings.json`, and `.claude/hooks/` contain
  Claude-specific runtime configuration.
- `.github/instructions/`, `.github/agents/`, and `.github/hooks/` contain
  Copilot/VS Code-specific runtime configuration.
- Project `memory/` directories contain domain knowledge for their owning
  project and must not be flattened into the shared tree.

## Verification

Use the activation sequence and diagnostics defined by the target child
project's `CLAUDE.md`. Do not rely on static path checks in this document;
container mounts, repository paths, and available tools can vary.

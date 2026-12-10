# Coding Standards for AI Agents

## Purpose

This document defines the coding practices an AI agent must follow when writing, modifying, or reviewing code.

**Mandatory:** every agent must read and follow this document, together with
`must-follow-rules.md`, for any code change or new code. `must-follow-rules.md`
is the compact, high-signal pre-edit checklist (specific patterns, mostly
Python/linter-driven); this document is the broader standard covering design,
testing, security, and completion quality. Neither replaces the other - read
both before editing code.

## 1. Code Structure and Design

1. Keep utility methods together in one utility class or module when they serve the same purpose.
2. Keep closely related and dependent methods together in the same class or module.
3. Do not create large "god classes." A class should have one clear responsibility and should be split when it becomes difficult to understand, test, or maintain.
4. Keep the code simple, readable, and easy to understand. Prefer clarity over cleverness.
5. Follow the KISS principle: "Keep It Simple."
6. Do not reinvent existing functionality. Reuse approved libraries, shared utilities, framework features, and existing project patterns.
7. Follow the project's existing architecture, naming conventions, formatting rules, and design patterns unless there is a documented reason to change them.
8. Keep related code close together, while maintaining clear separation between business logic, data access, configuration, validation, and presentation.
9. Avoid unnecessary abstraction, premature optimization, duplicated logic, and speculative features.
10. Keep changes focused. Do not modify unrelated files or refactor large areas unless required for the task.

## 2. Functions, Methods, and Code Blocks

11. Keep methods and code blocks small and focused on one task.
12. Define clear inputs, outputs, side effects, and failure behavior for every public function or method.
13. Document each function, method, class, and non-obvious code block with:
    - Purpose.
    - Input parameters and types.
    - Return value and type.
    - Exceptions or error conditions.
    - Important side effects or assumptions.
14. Use descriptive names for classes, methods, variables, constants, and parameters.
15. Avoid ambiguous names such as `data`, `info`, `value`, `temp`, or `process` unless their meaning is clear from context.
16. Avoid excessive nesting. Use early returns, guard clauses, or smaller helper methods where they improve readability.
17. Avoid methods with too many parameters. Use a well-defined object or configuration structure when appropriate.
18. Keep input validation at the boundary of a function or service rather than allowing invalid data to flow through the system.
19. Make each block easy to test and clearly define what goes in and what comes out.
20. Comments should explain why something is done, not simply repeat what the code already says.

## 3. Testing and Quality

21. Every new behavior must include appropriate automated tests.
22. Test normal cases, boundary cases, invalid inputs, missing values, failure paths, and expected exceptions.
23. Write unit tests for individual functions and integration tests for interactions between components.
24. Ensure tests are deterministic, isolated, and repeatable.
25. Do not mark tests as passed without actually running them.
26. Run the relevant test suite after making changes.
27. Run the project's formatter, linter, type checker, and static-analysis tools when available.
28. Do not ignore, suppress, or disable warnings unless there is a documented and justified reason.
29. Review the final diff to confirm that:
    - Only intended files changed.
    - No debugging code remains.
    - No commented-out obsolete code remains.
    - No secrets, credentials, tokens, or personal data were added.
30. Do not reduce existing test coverage or break existing functionality without explicitly documenting the reason.
30a. See `must-follow-rules.md` R-15 (initialize try-assigned variables before `try:` so pyright/pytype don't flag them as possibly unbound).

## 4. Security and Reliability

31. Treat all external input as untrusted, including user input, API responses, files, database values, environment variables, and message queues.
32. Validate input on the trusted side using the expected type, format, length, range, and allowed values. Prefer allowlists over blocklists.
33. Use parameterized queries or the project's approved data-access library. Never build SQL or commands through unsafe string concatenation.
34. Encode output according to its context, such as HTML, JavaScript, URL, shell, or SQL.
35. Never hard-code passwords, API keys, access tokens, certificates, or other secrets.
36. Use the approved secrets-management and configuration mechanisms.
37. Apply least-privilege access to users, services, files, databases, and APIs.
38. Use established cryptographic libraries. Never create custom encryption, hashing, authentication, or security algorithms.
39. Handle errors safely:
    - Do not expose stack traces, credentials, internal paths, or sensitive implementation details to users.
    - Log enough information for diagnosis without logging secrets or sensitive personal data.
    - Fail safely and predictably.
40. Check third-party dependencies for approval, licensing, maintenance status, and known vulnerabilities before adding them.
41. Add timeouts, retries with limits, cancellation, and resource cleanup where external calls or long-running operations are involved.
42. Make operations idempotent where retries or repeated execution are possible.
42a. See `must-follow-rules.md` R-05 (use `subprocess.Popen`, never `subprocess.run`/`subprocess.check_output`/`os.system`, to avoid leaking args in exceptions).

## 5. Agent-Specific Requirements

43. Before writing code, inspect the repository structure, relevant files, configuration, tests, and existing implementations.
44. First determine whether the required functionality already exists. Reuse or extend it instead of creating a duplicate implementation.
45. State the intended change briefly before implementation, including affected files and the validation plan.
46. Do not make assumptions about APIs, schemas, file locations, dependencies, or business rules. Verify them from the codebase or authoritative documentation.
47. Preserve backward compatibility unless the task explicitly requires a breaking change. See `must-follow-rules.md` R-04 for the exception (no shims needed for code with no external consumers yet).
48. Do not change public interfaces, database schemas, configuration formats, or behavior without identifying the impact.
49. Make the smallest complete change that solves the problem.
50. Do not add new dependencies when the standard library, an existing project dependency, or an existing utility can solve the problem.
51. Never hide failures by swallowing exceptions, returning misleading default values, or bypassing validation.
52. Do not claim that code works, tests pass, or a requirement is complete unless it has been verified.
53. After implementation, explain:
    - What was changed.
    - Why it was changed.
    - Which tests and checks were run.
    - Any limitations, assumptions, or follow-up work.
54. If requirements conflict or are incomplete, stop and ask for clarification rather than implementing a risky assumption.

## 6. Mandatory Completion Checklist

Before considering the task complete, the agent must confirm:

- [ ] The code follows the existing project structure and style.
- [ ] Utility and dependent methods are organized by responsibility and cohesion.
- [ ] Functions have clear inputs, outputs, and documentation.
- [ ] The implementation is simple and avoids unnecessary duplication.
- [ ] Input validation and error handling are present.
- [ ] Security-sensitive data is protected.
- [ ] Automated tests cover the new or changed behavior.
- [ ] Tests, formatting, linting, and type checks were run where applicable.
- [ ] No unrelated files or behavior were changed.
- [ ] The final diff was reviewed.
- [ ] The implementation and verification results are accurately reported.

## 7. Text and Encoding

55. See `must-follow-rules.md` R-13 (ASCII punctuation in logs/CLI/terminal-facing strings; avoid Unicode punctuation that renders as mojibake).

## Important Design Note

Utility methods should be kept together when they are cohesive, not merely because they are utilities. Otherwise, a single utility class can become difficult to maintain and violate the single-responsibility principle.
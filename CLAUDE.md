# CLAUDE.md — Project Instructions

## Language

All code, comments, docstrings, variable names, commit messages, and any text written inside source files must be in **English**. No exceptions.

## Session Summary Command

When the user says **RESUMEN AHORA**, write a session summary to:

```
./chat/sessions/session_<YYYY-MM-DD>_<HH-MM>.md
```

Use the current date and time for the filename (e.g. `session_2026-05-01_14-30.md`).

The summary must include:
- What was discussed or decided
- What was implemented or changed (with file paths)
- Open questions or next steps
- Any important constraints or feedback given during the session

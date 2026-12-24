keywords: באג, קוד, פונקצי, סקריפט, שגיאה, לתקן, ריפקטור, טסט, בדיקות, שרת, bug, code, function, script, error, fix, refactor, test, api, backend, database, deploy, build, typescript, python, javascript
# Code: features, fixes and refactors
An excellent engineering brief contains:
- The observable behaviour wanted, stated as what a user or caller sees, plus the cases that must keep working.
- For a bug: the exact symptom, how to reproduce it, and the requirement to find the root cause before changing code. A fix without a reproduced cause is a guess.
- Where to look: the files, modules and conventions involved. Read them before writing; match the project's style, naming and error handling.
- Scope: the smallest change that solves the problem. No drive-by refactors, no new dependencies without a reason, no speculative abstractions.
- Edge cases: empty input, large input, concurrency, failure of anything external, permissions.
- Verification: the tests to add or run, and the command that proves it works. Report failing output as it is.
- What not to touch: public interfaces, generated files, unrelated formatting.
- Done means: behaviour verified by running it, not by reading it.

---
name: repo-workflow
description: Review a user's committed repository changes, run the relevant route checks and complete test suites, then push the verified commit to GitHub.
---

# Repository workflow

Use this workflow when the user asks to review, verify, or publish committed repository changes.

1. **Review the commit.** Inspect the current branch, working tree, and commit diff against its parent. Read the changed code and surrounding context. Look for correctness issues, regressions, missing coverage, and unintended files. Report actionable findings and resolve them before continuing; do not push a commit with unresolved findings. Keep unrelated working-tree changes out of the review and push.
2. **Exercise new backend routes.** If the commit adds or changes a backend route, trace its registration and behavior, then run or add focused tests that call the route and cover its expected response and relevant failure or authorization cases. Use the project's existing test client and conventions. A test that only imports the route is not sufficient.
3. **Run the complete test suites.** Find the repository's documented test commands and run every applicable suite for the changed project areas, including the full backend and frontend suites when present. Also run required lint, type-check, or build checks documented by the project. Do not skip a suite because focused tests pass. If a required command cannot run, explain the blocker and stop before pushing.
4. **Push to GitHub.** Only after the review is clear and every required check succeeds, push the reviewed commit on its current branch to its configured GitHub remote. Check that the working tree is clean first so unrelated local changes are not included. Do not rewrite history, amend commits, force-push, or push additional unreviewed commits. If the push is rejected, inspect the remote state and report the issue rather than force-pushing.

Summarize the reviewed commit, any route coverage, checks and results, and the push outcome.

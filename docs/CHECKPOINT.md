# Checkpoint

Read this first when continuing the work.

## Done
- Backend, frontend, lab runner, admin, exams, spaced repetition, analytics, backup/restore, CI.
- Content: Container Internals course complete (8 lessons). Linux 2 lessons; each other track 1.

## Verified, and how
- Backend: 104 tests on PostgreSQL 16. Lab runner: 21 tests on real containers, including isolation from the inside.
- Whole Compose stack plus `ops/smoke.py --restore` and `e2e/run.mjs`, in a workspace where Docker Hub was blocked. The base images there were **local stand-ins built on Ubuntu 24.04** (Python 3.12, PostgreSQL 16, nginx 1.24), not the official ones named in the Dockerfiles.

## Not verified yet
- Build and run with the official base images: the `stack` job in CI does this on the first push.
- Deployment on the VPS. Rootless Docker and gVisor for labs.

## Next
1. First green CI run, then deploy with docs/DEPLOY.md.
2. Take the diagnostic exam in the app. Write the next lessons where it shows gaps.
3. More questions per concept: most have 3, the minimum for mastery, so repeats show up quickly in topic exams.

## Decisions
- YAML in git is the source of curriculum; the database is the source of progress.
- Labs opt-in because of the Docker socket. No sign-up page: one owner, accounts are created on the server.
- No separate `chapters` table; a chapter is a label on the lesson.

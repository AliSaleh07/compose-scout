# Cyber Academy

A self-hosted learning platform for Linux, networking, Docker, DevOps, AWS, cloud security, Terraform, Kubernetes, DevSecOps, monitoring and system design. Lessons are in Egyptian Arabic with English terminology. It runs on one server and has no external service at runtime.

| Area | What is there |
|---|---|
| Curriculum | 11 tracks, 28 concepts. One complete course (Container Internals, 8 lessons) and 11 further lessons, at least one per track |
| Practice | 11 auto-graded labs in isolated containers with a browser terminal, hints and reset |
| Assessment | 76 questions of 7 types plus practical lab tasks; diagnostic, topic, random, module-final and practical exams, timed or not |
| Progress | Evidence-based mastery, repeated mistakes, SM-2 flashcards (36), study time, 6 projects with milestones |
| Admin | Edit every content type, live lesson preview, images, import/export, health |

## Architecture

```mermaid
flowchart LR
  B[Browser] --> P[Your TLS proxy] --> W[web: nginx + React]
  W -->|/api| A[api: FastAPI] --> D[(PostgreSQL)]
  W -->|/ws/terminal| R[lab-runner]
  A -->|start, check, stop| R --> S[sandbox containers<br/>no network, no root, no capabilities]
  K[backup] --> D
```

- `backend/`: modular monolith. `content.py` validates all content, `grading.py` grades, `mastery.py` turns evidence into levels.
- `lab-runner/`: the only component with Docker access. It accepts a session id and scripts, never an image, mount or flag. It cannot reach the database.
- `content/`: the curriculum as YAML, imported on every start. Rows edited in the admin UI are left alone.
- `ops/`: setup, nginx, backup, restore, smoke test. `e2e/`: browser walkthrough.

A concept is **mastered** only with 3+ questions answered at 85%+ and, where a lab covers it, a passed lab. Opening a lesson counts for nothing.

## Start

See [docs/DEPLOY.md](docs/DEPLOY.md). API reference: `/api/docs` on a running instance. Writing content: [docs/CONTENT.md](docs/CONTENT.md). Project state: [docs/CHECKPOINT.md](docs/CHECKPOINT.md).

## Tests

```bash
cd backend && pytest        # needs PostgreSQL, see TEST_DATABASE_URL in tests/conftest.py
cd lab-runner && pytest     # needs Docker and the sandbox image
python3 ops/smoke.py        # against a running stack
```

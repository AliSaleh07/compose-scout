# Content format

Files in `content/**/*.yaml`, the admin editor and import/export share one schema: `backend/app/content.py`. Invalid content is refused with the exact field, and an import is all or nothing.

Sections: `tracks, concepts, courses, modules, lessons, labs, questions, flashcards, projects`. Rows refer to parents by `slug`. Slugs are permanent because progress is stored against them.

**Lesson blocks:** `md`, `code` (with `notes` per line), `terminal` (`cmd`, `out`, `why`, `guess`), `diagram` (`nodes`, `edges`, `frames` for the step-through), `table`, `compare`, `callout` (`note|warn|security|production`), `expand`, `steps`, `challenge`, `image`. Status `planned` shows an outline entry without a body.

**Question answers**

| type | answer |
|---|---|
| mcq, troubleshoot | `{value: 0}` option index |
| multi | `{value: [0, 2]}`; a wrong pick cancels a right one |
| truefalse | `{value: true}` |
| config | `{value: [3, 7]}` line numbers of `code`, from 1 |
| predict | `{accept: ["137"]}` |
| short | `{model: "...", points: [{label: "...", any: ["keyword", "كلمة"]}]}` one point per idea, matched by keyword |

**Lab checks** are Python. The runner supplies `H` (home), `read(path)`, `sh(cmd) -> (code, output)`, `json`, `os`, `re`, `stat`:

```python
@task("first")
def _():
    return os.path.exists(H + "/done"), "message shown to the learner"
```

Every lab needs a reference solution in `lab-runner/tests/solutions.py`; the test proves the lab fails untouched and passes when solved. The sandbox has no network and no root, so Docker, Terraform, AWS and Kubernetes labs grade files and evidence, not live services.

Apply file changes: `docker compose up -d --build api`. To also overwrite rows edited in the UI: `docker compose exec api python -m app.cli seed --force`.

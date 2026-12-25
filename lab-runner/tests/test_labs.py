import pytest
from conftest import LABS
from solutions import SOLUTIONS

from runner import main


def results(api, sid, lab):
    r = api.post(f"/sessions/{sid}/check", json={"script": lab["check"]})
    assert r.status_code == 200, r.text
    return {x["id"]: x for x in r.json()["results"]}


def test_every_lab_has_a_reference_solution():
    assert set(LABS) == set(SOLUTIONS)


@pytest.mark.parametrize("slug", LABS)
def test_lab_fails_untouched_and_passes_when_solved(api, session, slug):
    lab = LABS[slug]
    sid = session(lab["setup"])
    before = results(api, sid, lab)
    assert set(before) == {t["id"] for t in lab["tasks"]}
    assert not all(r["ok"] for r in before.values()), "an untouched lab must not pass"
    code, out = main.run_script(main.container(sid), SOLUTIONS[slug], ["bash", "-c"], 25)
    assert code == 0, out.decode()
    after = results(api, sid, lab)
    assert all(r["ok"] for r in after.values()), [r for r in after.values() if not r["ok"]]

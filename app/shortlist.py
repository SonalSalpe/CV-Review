"""Step 0, before "find, then judge": a quick ranking of ALL CVs, so only the best N go to the
slow Qwen judge.
"""
import numpy as np

from retrieval import embed, split_cv
from scoring import make_label


def scored_rows(checklist_rows):
    return [row for row in checklist_rows if row["weight"] > 0]


def quick_score(cv_text, rows, requirement_matrix, weights):
    """{'score', 'closest'} for one CV, or None if the CV has no usable lines."""
    parts = [part for unit in split_cv(cv_text) for part in unit["parts"]]
    if not parts or not rows:
        return None
    part_matrix = np.asarray(embed(parts), dtype=np.float64)
    best = (part_matrix @ requirement_matrix.T).max(axis=0)          # best CV line per requirement
    score = float((best * weights).sum() / weights.sum())
    order = np.argsort(-best)
    return dict(score=round(score, 3),
                closest=[(make_label(rows[i]["requirement"]), round(float(best[i]), 3)) for i in order])


def rank_cvs(cvs, checklist_rows, text_key="redacted", on_progress=None):
    """Adds cv['quick'] = {'score', 'rank', 'closest'} to every CV and returns them best first.
    CVs without usable lines get score 0 and go to the end."""
    rows = scored_rows(checklist_rows)
    if not rows:
        return list(cvs)
    requirement_matrix = np.asarray(embed([row["requirement"] for row in rows]), dtype=np.float64)
    weights = np.array([row["weight"] for row in rows], dtype=np.float64)
    for number, cv in enumerate(cvs, start=1):
        cv["quick"] = quick_score(cv[text_key], rows, requirement_matrix, weights) or dict(score=0.0, closest=[])
        if on_progress:
            on_progress(number, len(cvs))
    ranked = sorted(cvs, key=lambda cv: -cv["quick"]["score"])
    for rank, cv in enumerate(ranked, start=1):
        cv["quick"]["rank"] = rank
    return ranked


if __name__ == "__main__":
    # Self-test without Ollama: python shortlist.py
    import hashlib
    import re

    import retrieval

    class FakeClient:
        """Bag of words hashed into 64 numbers: shared words = similar vectors."""
        calls = 0

        def embed(self, model, input):
            FakeClient.calls += 1
            out = []
            for text in input:
                v = [0.0] * 64
                for w in re.findall(r"[a-z]+", text.lower()):
                    v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
                out.append(v)
            return type("R", (), {"embeddings": out})()

    retrieval.client = FakeClient()
    rows = [dict(id="R-1", requirement="Python development", weight=3),
            dict(id="R-2", requirement="Docker and Kubernetes", weight=2),
            dict(id="R-3", requirement="Team spirit", weight=0)]
    cvs = [dict(file="chef.pdf", redacted="EXPERIENCE\nHead chef in an Italian restaurant kitchen"),
           dict(file="dev.pdf", redacted="SKILLS\nPython, Docker, Kubernetes\nEXPERIENCE\nPython development at Acme"),
           dict(file="ops.pdf", redacted="SKILLS\nDocker, Kubernetes, Terraform")]
    ranked = rank_cvs(cvs, rows)
    assert [c["file"] for c in ranked] == ["dev.pdf", "ops.pdf", "chef.pdf"], [(c["file"], c["quick"]) for c in ranked]
    assert ranked[0]["quick"]["rank"] == 1 and len(ranked[0]["quick"]["closest"]) == 2   # weight-0 row skipped
    before = FakeClient.calls
    retrieval.embed(["SKILLS: Python", "Python development"])                            # already embedded
    assert FakeClient.calls == before, "cache should answer without calling Ollama"
    print("All checks passed.")

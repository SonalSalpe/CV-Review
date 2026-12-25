"""

Each line shows who found it:  M = meaning search   W = word search   J = job line (years rows)
"""
import sys
import time

from jd_checklist import create_jd_checklist
from redaction import redact_personal_details
from retrieval import find_evidence, split_cv
from text_extraction import extract_text

SHORT = {"meaning": "M", "words": "W", "job": "J"}


def read(path):
    if path.lower().endswith(".txt"):
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    with open(path, "rb") as handle:
        return extract_text(handle)


if __name__ == "__main__":
    jd_path, cv_path = sys.argv[1], sys.argv[2]
    rows = create_jd_checklist(read(jd_path))          # uses the cached checklist if it exists
    cv_text = redact_personal_details(read(cv_path))

    print(f"The CV was cut into {len(split_cv(cv_text))} lines.\n")
    started = time.perf_counter()
    found = find_evidence(rows, cv_text)
    print(f"Search took {time.perf_counter() - started:.1f} s\n")

    for row in rows:
        if row["weight"] == 0:
            continue
        print(f'{row["id"]}  {row["requirement"]}')
        for hit in found[row["id"]]:
            who = "".join(SHORT[f] for f in hit["found_by"])
            print(f'   {who:3} {hit["score"]:.2f}  [{hit["section"] or "-"}]  {hit["line"][:100]}')
        print()

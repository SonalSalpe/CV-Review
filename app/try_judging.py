"""Run "find, then judge" on one CV and show the result. Changes nothing in the app.
"""
import json
import sys
import time

from jd_checklist import create_jd_checklist
from judging import judge_and_check
from redaction import redact_personal_details
from scoring import explain, score_cv
from try_retrieval import read      # same file reader as before

ICON = {"full": "FULL     ", "partial": "PARTIAL  ", "not_found": "NOT FOUND"}

jd_path, cv_path = sys.argv[1], sys.argv[2]
show_lines = "--lines" in sys.argv[3:]
rows = create_jd_checklist(read(jd_path))
cv_text = redact_personal_details(read(cv_path))

started = time.perf_counter()
results, raw = judge_and_check(rows, cv_text)
seconds = time.perf_counter() - started
seen = {item["id"]: item for item in json.loads(raw)}

for r in results:
    model = "" if r["model_status"] == r["status"] else f'   (model said {r["model_status"]})'
    print(f'{r["id"]:5} {ICON[r["status"]]}  {r["label"]}{model}')
    if show_lines:
        print(f'        model saw: {seen[r["id"]]["model_saw"]}')
        for number, text in enumerate(seen[r["id"]]["lines"], 1):
            print(f'          {number}. {text[:105]}')
    if r["quote"]:
        for quote_line in r["quote"].splitlines():
            print(f'        evidence: {quote_line[:110]}')
    print(f'        reason:   {r["reason"]}')
    for flag in r["flags"]:
        print(f'        check:    {flag}')
    print()

sc = score_cv(results)
print(explain(results, sc))
print(f"\nJudging took {seconds:.0f} s for {len(results)} requirements.")

"""Judge every CV in a folder and compare the results with an answer key.
"""
import csv
import os
import sys
import time

from check_accuracy import main as check_accuracy
from jd_checklist import create_jd_checklist
from redaction import redact_personal_details
from try_retrieval import read

RESULT = {"full": "🟢 fully met", "partial": "🟡 partly met", "not_found": "🔴 not found"}   # as in app.py


def judge(rows, cv_text, auto=False):
    if auto:
        from judging import auto_judge
        return auto_judge(rows, cv_text)
    from judging import judge_and_check
    return judge_and_check(rows, cv_text)[0]


def save(results, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["Requirement", "Result", "Evidence from CV", "Please check", "Reason"])
        writer.writeheader()
        for r in results:
            writer.writerow({"Requirement": r["label"], "Result": RESULT[r["status"]],
                             "Evidence from CV": r["quote"].replace("\n", " | "),
                             "Please check": "; ".join(r["flags"]), "Reason": r["reason"]})


def main(jd_path, folder="test_files", key_path="answer_key.csv", auto=False):
    method = "auto" if auto else "new"
    out_dir = f"results_{os.path.splitext(os.path.basename(jd_path))[0].lower()}_{method}"
    os.makedirs(out_dir, exist_ok=True)
    rows = create_jd_checklist(read(jd_path))
    cvs = sorted(f for f in os.listdir(folder) if f.lower().endswith((".pdf", ".docx")))

    paths, total = [], 0.0
    for name in cvs:
        started = time.perf_counter()
        results = judge(rows, redact_personal_details(read(os.path.join(folder, name))), auto)
        seconds = time.perf_counter() - started
        total += seconds
        path = os.path.join(out_dir, os.path.splitext(name)[0] + ".csv")
        save(results, path)
        paths.append(path)
        print(f"{name:45} {seconds:5.0f} s")

    print(f"\n{method.upper()} method: {total:.0f} s for {len(cvs)} CVs "
          f"({total / max(len(cvs), 1):.0f} s per CV)\n")
    return check_accuracy(paths, key_path)


if __name__ == "__main__":
    args = sys.argv[2:]
    key = args[args.index("--key") + 1] if "--key" in args else "answer_key.csv"
    folder = args[args.index("--folder") + 1] if "--folder" in args else "test_files"
    main(sys.argv[1], folder=folder, key_path=key, auto="--auto" in args)

"""Compare the app's Excel export with the answer key and print the agreement.

"""
import collections
import csv
import sys

import openpyxl

RESULT = {"Met": "full", "Partly": "partial", "Not found": "not_found"}


def main(export_path, key_path):
    key = {}
    with open(key_path, encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            key[(row["candidate"].lower(), row["req_key"])] = (row["expected"], row["note"])

    details = list(openpyxl.load_workbook(export_path)["Details"].iter_rows(values_only=True))[1:]
    results = collections.defaultdict(dict)                   # first name -> {requirement text: status}
    for name, _check, requirement, _importance, result, *_rest in details:
        results[name.split()[0].lower()][requirement] = RESULT[result]

    right = sure_right = sure_total = 0
    per_requirement = collections.defaultdict(lambda: [0, 0])
    for (candidate, req_key), (expected, note) in key.items():
        found = [status for text, status in results[candidate].items() if req_key in text.lower()]
        actual = found[0] if found else "missing"
        sure = not note.startswith("UNSURE")
        sure_total += sure
        hit = actual == expected
        right += hit
        sure_right += hit and sure
        per_requirement[req_key][0] += hit
        per_requirement[req_key][1] += 1

    print(f"Total: {right} of {len(key)} agree ({right / len(key) * 100:.1f}%)")
    print(f"Without the UNSURE rows: {sure_right} of {sure_total} ({sure_right / sure_total * 100:.1f}%)\n")
    for req_key, (hits, total) in sorted(per_requirement.items(), key=lambda item: item[1][0] / item[1][1]):
        print(f"{req_key:14} {hits:3} of {total}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

"""Compare the tool's results with the answers a recruiter would give.

"""
import csv
import sys

STATUS = {"fully met": "full", "partly met": "partial", "not found": "not_found"}
ORDER = {"not_found": 0, "partial": 1, "full": 2}


def read_key(path="answer_key.csv"):
    key = {}
    with open(path, encoding="utf-8") as handle:
        for number, row in enumerate(csv.DictReader(handle), start=2):
            if row["expected"] not in ORDER:
                raise ValueError(f'{path}, line {number}: "{row["expected"]}" for {row["candidate"]} / '
                                 f'{row["req_key"]} must be full, partial or not_found')
            key[(row["candidate"].lower(), row["req_key"])] = (row["expected"], row["note"])
    return key


def read_export(path):
    """{requirement text: status} from one exported table."""
    results = {}
    with open(path, encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            requirement = (row.get("Requirement") or "").strip()
            result = (row.get("Result") or "").lower()
            for text, status in STATUS.items():
                if text in result:
                    results[requirement] = status
    return results


def candidate_of(path, names):
    stem = path.lower()
    for name in names:
        if name in stem:
            return name
    return None


def main(paths, key_path="answer_key.csv"):
    key = read_key(key_path)
    names = sorted({candidate for candidate, _ in key})
    right = wrong = 0
    sure_right = sure_total = 0           # rows whose note does not start with UNSURE
    mistakes = []

    for path in paths:
        candidate = candidate_of(path, names)
        if not candidate:
            print(f"{path}: file name does not contain a candidate from the key - skipped")
            continue
        results = read_export(path)
        hits = 0
        total = 0
        for (person, req_key), (expected, note) in key.items():
            if person != candidate:
                continue
            found = [status for text, status in results.items() if req_key in text.lower()]
            total += 1
            actual = found[0] if found else "missing"
            sure = not note.startswith("UNSURE")
            sure_total += sure
            if actual == expected:
                hits += 1
                sure_right += sure
            else:
                distance = abs(ORDER.get(actual, -1) - ORDER[expected])
                mistakes.append((candidate, req_key, expected, actual, distance, note))
        right += hits
        wrong += total - hits
        print(f"{candidate:12} {hits:2}/{total} correct")

    print(f"\nTotal: {right} of {right + wrong} correct ({right / (right + wrong) * 100:.0f}%)")
    if sure_total != right + wrong:
        print(f"Only rows the key is sure about: {sure_right} of {sure_total} correct "
              f"({sure_right / sure_total * 100:.0f}%)")
    if mistakes:
        print("\nDifferences (expected -> tool):")
        for candidate, req_key, expected, actual, distance, note in sorted(mistakes, key=lambda m: -m[4]):
            mark = "!!" if distance >= 2 else " ."
            print(f" {mark} {candidate:10} {req_key:36} {expected:9} -> {actual:9} {note}")
        print("\n !! = two steps apart (full vs not found), the mistakes that change the score most")
    return dict(right=right, total=right + wrong, sure_right=sure_right, sure_total=sure_total)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])

import re

DEGREE = re.compile(r"\b(degree|bachelor\w*|master\w*|b\.?sc|m\.?sc|diploma|phd|doctorate)\b", re.I)

POINTS = {"full": 1.0, "partial": 0.5, "not_found": 0.0}
GOOD, MEDIUM = 70, 50          # percent cut-offs: tune on real CVs


def score_cv(results):
    possible = sum(r["weight"] for r in results)
    earned = sum(r["weight"] * POINTS[r["status"]] for r in results)
    percent = round(earned / possible * 100, 1) if possible else 0.0

    label = "Good match" if percent >= GOOD else "Medium match" if percent >= MEDIUM else "Weak match"

    # Rule: a required item that is not fully met means the label cannot be "Good".
    required_gaps = [r["label"] for r in results if r["importance"] == "required" and r["status"] != "full"]
    capped = bool(required_gaps) and label == "Good match"
    if capped:
        label = "Medium match"

    return dict(earned=earned, possible=possible, percent=percent, label=label,
                required_gaps=required_gaps, capped=capped)


FILLER = re.compile(
    r"^(?:(?:strong|solid|proven|excellent|hands-on|good|very good|extensive)\s+)*"
    r"(?:(?:experience|knowledge|understanding|familiarity|background)\s+(?:of|with|in|using)\s+)?", re.I)


def make_label(text, limit=80):
    """Short name for a requirement, made in code (no model)."""
    text = FILLER.sub("", text.strip()).strip(" .")
    if len(text) > limit:
        cut = text[:limit].rfind(", ")
        if cut >= 25:
            text = text[:cut]                       # clean cut at a comma
        else:
            text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text[:1].upper() + text[1:]


def short(text, limit=160):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def explain(results, sc):
    """2-3 plain lines for the recruiter, filled from the verified results only."""
    full = [r for r in results if r["status"] == "full"]
    partial = [r for r in results if r["status"] == "partial"]
    gaps = sorted((r for r in results if r["status"] != "full"), key=lambda r: -r["weight"])
    to_check = sum(bool(r["flags"]) for r in results)

    lines = [f'{sc["label"]} ({sc["percent"]:.0f}%): {len(full)} of {len(results)} requirements '
             f'fully met, {len(partial)} partly met.']

    strengths = sorted(full, key=lambda r: -r["weight"])[:3]
    if strengths:
        lines.append("Strengths: " + ", ".join(r["label"] for r in strengths) + ".")

    last = ""
    if gaps:
        last = "Main gaps: " + ", ".join(
            f'{r["label"]} ({"partly met" if r["status"] == "partial" else "not found"})'
            for r in gaps[:3]) + "."
    if sc["capped"]:
        last += " Not rated Good because a required item is not fully met."
    if to_check:
        last += f" {to_check} item(s) should be checked manually."
    if last:
        lines.append(last.strip())
    return "\n\n".join(lines)


if __name__ == "__main__":
    # Self-test: python scoring.py
    R = lambda i, imp, w, st, flags=(): dict(id=i, requirement=i, label=i, importance=imp, weight=w,
                                              status=st, flags=list(flags))
    rows = [R("German", "required", 3, "partial", ["level not stated"]), R("Python", "unspecified", 2, "full"),
            R("SQL", "unspecified", 2, "partial"), R("Azure", "unspecified", 2, "not_found"),
            R("Docker", "preferred", 1, "full")]
    s = score_cv(rows)
    assert (s["earned"], s["possible"], s["percent"], s["label"]) == (5.5, 10, 55.0, "Medium match")
    s2 = score_cv([R("German", "required", 3, "partial"), R("Python", "unspecified", 2, "full"),
                   R("SQL", "unspecified", 2, "full")])          # 5.5 / 7 = 78.6% -> Good, but required partial
    assert s2["percent"] == 78.6 and s2["label"] == "Medium match" and s2["capped"]
    print(explain(rows, s))
    assert make_label("Strong experience with front-end frameworks") == "Front-end frameworks"
    print("All checks passed.")
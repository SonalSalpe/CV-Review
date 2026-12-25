"""Time every step of the pipeline on this machine and print a Markdown table for the README.
"""
import argparse
import io
import json
import os
import platform
import statistics
import subprocess
import time
import urllib.request
from datetime import datetime


def system_info(ollama_url):
    info = {"OS": f"{platform.system()} {platform.release()}", "Python": platform.python_version(),
            "CPU": platform.processor() or platform.machine(), "CPU cores": os.cpu_count()}
    try:                                                     # Linux / Docker: nicer CPU name and RAM
        with open("/proc/cpuinfo") as handle:
            for line in handle:
                if line.startswith("model name"):
                    info["CPU"] = line.split(":", 1)[1].strip()
                    break
        with open("/proc/meminfo") as handle:
            kb = int(handle.readline().split()[1])
            info["RAM"] = f"{kb / 1024 / 1024:.0f} GB"
    except OSError:
        pass
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10)
        if gpu.returncode == 0 and gpu.stdout.strip():
            info["GPU"] = gpu.stdout.strip().replace("\n", "; ")
    except (OSError, subprocess.TimeoutExpired):
        pass
    info.setdefault("GPU", "none visible to this process (Ollama may still use one, see below)")
    try:
        with urllib.request.urlopen(f"{ollama_url.rstrip('/')}/api/version", timeout=5) as response:
            info["Ollama"] = json.load(response).get("version", "?")
    except Exception:
        info["Ollama"] = "not reachable"
    return info


def model_placement(ollama_url):
    """Which models are loaded and how much of each sits in GPU memory (Ollama /api/ps)."""
    try:
        with urllib.request.urlopen(f"{ollama_url.rstrip('/')}/api/ps", timeout=5) as response:
            models = json.load(response).get("models", [])
    except Exception:
        return {}
    placement = {}
    for m in models:
        size, vram = m.get("size") or 0, m.get("size_vram") or 0
        share = vram / size if size else 0
        placement[m.get("name", "?")] = ("100% GPU" if share > 0.99 else "100% CPU" if share < 0.01
                                         else f"{share:.0%} GPU / {1 - share:.0%} CPU")
    return placement


class File(io.BytesIO):
    """What extract_text expects: an in-memory file with a .name (like a Streamlit upload)."""
    def __init__(self, path):
        with open(path, "rb") as handle:
            super().__init__(handle.read())
        self.name = path


def duration(seconds):
    if seconds < 90:
        return f"{seconds:.0f} s"
    if seconds < 5400:
        return f"{seconds / 60:.0f} min"
    return f"{seconds / 3600:.1f} h"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("jd")
    parser.add_argument("cv_folder")
    parser.add_argument("--judge", type=int, default=3)
    parser.add_argument("--out")
    args = parser.parse_args()

    from jd_checklist import MODEL, create_jd_checklist
    from judging import auto_judge, judge_and_check
    from redaction import redact_personal_details
    from retrieval import EMBED_MODEL
    from shortlist import rank_cvs
    from text_extraction import extract_text

    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    info = system_info(ollama_url)
    steps = []          # (step, CVs, total seconds, seconds per CV or None, note)

    def timed(name, count, function, note=""):
        started = time.perf_counter()
        result = function()
        seconds = time.perf_counter() - started
        steps.append((name, count, seconds, seconds / count if count else None, note))
        print(f"  {name}: {seconds:.1f} s")
        return result

    if args.jd.lower().endswith(".txt"):
        with open(args.jd, encoding="utf-8") as handle:
            jd_text = handle.read()
    else:
        jd_text = extract_text(File(args.jd))
    files = sorted(os.path.join(args.cv_folder, f) for f in os.listdir(args.cv_folder)
                   if f.lower().endswith((".pdf", ".docx")))
    print(f"{len(files)} CVs, model {MODEL}, embeddings {EMBED_MODEL}")

    started = time.perf_counter()
    rows = create_jd_checklist(jd_text)
    seconds = time.perf_counter() - started
    steps.append(("1. Checklist from the JD (Qwen)", None, seconds, None,
                  "from cache: delete .checklist_cache to time a fresh run" if seconds < 2 else "fresh"))
    print(f"  checklist: {seconds:.1f} s, {len(rows)} requirements")

    def read_all():
        cvs = []
        for path in files:
            try:
                text = extract_text(File(path))
            except ValueError:
                continue                                  # unreadable (e.g. scanned): skipped
            cvs.append(dict(file=os.path.basename(path), redacted=redact_personal_details(text)))
        return cvs
    cvs = timed("2. Read + redact", len(files), read_all)
    ranked = timed("3. Quick ranking (bge-m3)", len(cvs), lambda: rank_cvs(cvs, rows),
                   "includes embedding every CV line once")
    timed("4. Automatic reports (no LLM)", len(cvs), lambda: [auto_judge(rows, c["redacted"]) for c in cvs],
          "embeddings already cached")

    per_cv = []
    if args.judge > 0:
        top = ranked[:args.judge]

        def judge_all():
            for c in top:
                one = time.perf_counter()
                judge_and_check(rows, c["redacted"])
                per_cv.append(time.perf_counter() - one)
                print(f"    {c['file']}: {per_cv[-1]:.0f} s")
        scored = sum(r["weight"] > 0 for r in rows)
        timed("5. AI check (Qwen)", len(top), judge_all,
              f"{scored} scored requirements, one call each; first CV includes model loading")

    placement = model_placement(ollama_url)

    # ---------------------------------------------------------------- report
    lines = [f"### Benchmark ({datetime.now():%Y-%m-%d})", "", "**System**", "", "| | |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in info.items()]
    lines += [f"| LLM | {MODEL} |", f"| Embedding model | {EMBED_MODEL} |"]
    lines += [f"| Placement: {name} | {where} |" for name, where in placement.items()]
    lines += ["", f"**Run:** {len(files)} CVs, {len(rows)} requirements", "",
              "| Step | CVs | Total | Per CV | Note |", "|---|---|---|---|---|"]
    for name, count, seconds, each, note in steps:
        lines.append(f"| {name} | {count if count is not None else '-'} | {seconds:.1f} s | "
                     f"{f'{each:.1f} s' if each is not None else '-'} | {note} |")
    if per_cv:
        typical = statistics.median(per_cv)
        lines += ["", f"**AI check per CV:** median {duration(typical)} (min {duration(min(per_cv))}, max {duration(max(per_cv))}). Projection:"]
        auto_step = next(s for s in steps if s[0].startswith("4."))
        quick = next(s for s in steps if s[0].startswith("3."))
        for n in (50, 100):
            all_ai = n * typical
            first = quick[3] * n + auto_step[3] * n + min(10, n) * typical
            lines.append(f"- {n} CVs: every CV AI-checked takes about {duration(all_ai)}. With the shortlist "
                         f"(top 10 AI-checked, the rest automatic), first results after about {duration(first)}; "
                         f"the background check finishes the rest after about {duration(all_ai)} in total.")
    report = "\n".join(lines)
    print("\n" + report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(report + "\n")
        print(f"\nSaved to {args.out}")


if __name__ == "__main__":
    main()

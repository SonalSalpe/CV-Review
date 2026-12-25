"""CV Review: The recruiter adds one job description and several CVs and clicks Analyze.

"""
import hashlib
import io
import json
import os
import time

import streamlit as st

from background import WORKER
from jd_checklist import CHECKLIST_VERSION, create_jd_checklist
from judging import auto_judge
from redaction import redact_personal_details
from scoring import explain, score_cv, short
from shortlist import rank_cvs
from text_extraction import extract_text
from ui_text import (CORE, NICE, biggest_gaps, count_text, display_name, explanation, job_title,
                     one_liner)


st.set_page_config(page_title="CV Review", layout="wide")

inspector = st.sidebar.checkbox("Inspector view (technical details)", value=False)
live_updates = st.sidebar.checkbox("Update results automatically", value=True,
                                   help="Show background results as they finish. Turn off to read "
                                        "without the page changing.")

file_types = ["pdf", "docx"]
ICONS = {"full": "🟢 fully met", "partial": "🟡 partly met", "not_found": "🔴 not found"}
AUTO_ICONS = {"full": "🟢 likely met", "partial": "🟡 possibly met", "not_found": "🔴 not found"}
IMPORTANCE = {"required": "Required", "unspecified": "Core",
              "preferred": "Nice to have", "degree": "Degree (low weight)", "not_scored": "Not scored"}
LABEL_COLOR = {"Good match": "green", "Medium match": "orange", "Weak match": "gray"}
VERIFIED, AUTOMATIC = "AI-verified", "Automatic (not AI-verified)"

# The last analysis is saved here, so the results screen can be reopened without
# running the model again.
SAVE_DIR = os.path.join(os.getenv("DATA_DIR", "."), ".last_results")


# ------------------------------------------------------------------ analysis steps

def read_cv(number, cv_file):
    """Read and redact one CV (fast, no model). status 'ready' or 'unreadable'."""
    cv = dict(id=f"CV-{number}", file=cv_file.name)
    try:
        text = extract_text(cv_file)
    except ValueError as error:
        return dict(cv, status="unreadable", message=str(error))
    except Exception:
        return dict(cv, status="unreadable", message="Could not read this file. Please check the document.")
    if not text.strip():
        return dict(cv, status="unreadable", message="No readable text found in this document.")
    return dict(cv, status="ready", text=text, redacted=redact_personal_details(text))


def judgment_key(checklist_rows, redacted):
    """Same checklist + same CV text = same judgment, so a CV is never judged twice."""
    payload = json.dumps(checklist_rows, sort_keys=True, ensure_ascii=False) + "\x00" + redacted
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def judge_cv(cv, checklist_rows):
    """The slow part: Qwen checks every requirement. Returns the CV with status 'ok' or 'failed'."""
    try:
        outcome, cached = WORKER.judge_now(cv["key"], checklist_rows, cv["redacted"])
    except ConnectionError:
        raise
    except Exception as error:
        return dict(cv, status="failed", message=f"{type(error).__name__}: {error}")
    return dict(cv, **outcome, cached=cached)


def auto_report(cv, checklist_rows):
    """Instant report without Qwen (about a second; the vectors are already cached)."""
    verified = WORKER.result(cv["key"])              # already checked by the AI earlier? use that
    if verified:
        return dict(cv, **verified, cached=True)
    try:
        started = time.perf_counter()
        results = auto_judge(checklist_rows, cv["redacted"])
        seconds = time.perf_counter() - started
    except ConnectionError:
        raise
    except Exception as error:
        return dict(cv, status="failed", message=f"{type(error).__name__}: {error}")
    sc = score_cv(results)
    return dict(cv, status="ok", auto=True, results=results, score=sc,
                explanation=explain(results, sc), seconds=seconds, raw="(automatic check, no model)")


def apply_background_results(analysis):
    """Swap automatic reports for AI-verified ones that the background check has finished."""
    upgraded = 0
    for c in analysis["candidates"]:
        if c.get("auto") and c.get("key"):
            outcome = WORKER.result(c["key"])
            if outcome:
                c.update(outcome, auto=False)
                upgraded += 1
    return upgraded


def evidence_rows(results):
    """One row per requirement: the result and the CV line it is based on."""
    rows = []
    for r in results:
        evidence = short(r["quote"])
        if r["years"]:
            evidence += f"  (about {r['years']:g} years in total)"
        icons = AUTO_ICONS if r.get("auto") else ICONS
        row = {"Requirement": r["label"], "Importance": IMPORTANCE[r["importance"]],
               "Result": icons[r["status"]], "Evidence from CV": evidence,
               "Please check": "; ".join(r["flags"])}
        if inspector:
            row.update({"Weight": r["weight"], "Model said": r["model_status"],
                        "Quote found in CV": "✔" if r["quote_ok"] else "✘",
                        "Years found": r["years"], "Years needed": r["years_needed"],
                        "Reason": r["reason"]})
        rows.append(row)
    return rows


# ------------------------------------------------------------------ saving and export

def save_analysis(analysis, cv_bytes):
    """Keep the last analysis (and the CV files, for "Open CV") on disk."""
    os.makedirs(SAVE_DIR, exist_ok=True)
    with open(os.path.join(SAVE_DIR, "analysis.json"), "w", encoding="utf-8") as handle:
        json.dump(analysis, handle, ensure_ascii=False, default=str)
    for name, data in cv_bytes.items():
        with open(os.path.join(SAVE_DIR, os.path.basename(name)), "wb") as handle:
            handle.write(data)


def load_analysis():
    with open(os.path.join(SAVE_DIR, "analysis.json"), encoding="utf-8") as handle:
        analysis = json.load(handle)
    cv_bytes = {}
    for c in analysis["candidates"]:
        path = os.path.join(SAVE_DIR, os.path.basename(c["file"]))
        if os.path.exists(path):
            with open(path, "rb") as handle:
                cv_bytes[c["file"]] = handle.read()
    return analysis, cv_bytes


def export_tables(ordered):
    """Two tables: a summary per candidate, and every requirement with its evidence."""
    summary, details = [], []
    for c in ordered:
        name = display_name(c["file"])
        if c["status"] != "ok":
            summary.append({"Candidate": name, "File": c["file"], "Check": "Not analysed",
                            "Score (%)": None, "Match": "Not analysed",
                            "Explanation": c.get("message", "")})
            continue
        results, sc = c["results"], c["score"]
        auto = bool(c.get("auto"))
        summary.append({"Candidate": name, "File": c["file"], "Check": AUTOMATIC if auto else VERIFIED,
                        "Score (%)": round(sc["percent"]), "Match": sc["label"],
                        "Core requirements": count_text(results, CORE),
                        "Nice to have": count_text(results, NICE),
                        "Biggest gap": ", ".join(biggest_gaps(results)) or "None",
                        "Quick rank": c.get("quick", {}).get("rank"),
                        "Explanation": explanation(results, sc)})
        words = ({"full": "Likely met", "partial": "Possibly met", "not_found": "Not found"} if auto else
                 {"full": "Met", "partial": "Partly", "not_found": "Not found"})
        for r in results:
            details.append({"Candidate": name, "Check": AUTOMATIC if auto else VERIFIED,
                            "Requirement": r["requirement"], "Importance": IMPORTANCE[r["importance"]],
                            "Result": words[r["status"]], "Evidence from CV": r["quote"],
                            "Please check": "; ".join(r["flags"])})
    return summary, details


def export_buttons(ordered):
    """Excel with two sheets if openpyxl is installed, otherwise two CSV files."""
    import pandas as pd
    summary, details = export_tables(ordered)
    try:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            pd.DataFrame(summary).to_excel(writer, sheet_name="Summary", index=False)
            pd.DataFrame(details).to_excel(writer, sheet_name="Details", index=False)
        st.download_button("Export results", buffer.getvalue(), file_name="cv_review_results.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           type="primary")
    except ImportError:
        st.download_button("Export summary (CSV)", pd.DataFrame(summary).to_csv(index=False),
                           file_name="cv_review_summary.csv", type="primary")
        st.download_button("Export details (CSV)", pd.DataFrame(details).to_csv(index=False),
                           file_name="cv_review_details.csv")


# ------------------------------------------------------------------ results screen

def card(container_border=True):
    """A bordered box; older Streamlit versions have no border option."""
    try:
        return st.container(border=container_border)
    except TypeError:
        return st.container()


def render_ranking(ranked):
    st.subheader("Ranking (AI-verified)")
    per_row = 4
    for start in range(0, len(ranked), per_row):
        columns = st.columns(per_row)
        for place, (column, c) in enumerate(zip(columns, ranked[start:start + per_row]), start=start + 1):
            with column, card():
                st.caption(f"#{place}")
                st.markdown(f"**{display_name(c['file'])}**")
                if c["status"] != "ok":
                    st.markdown(":gray[Not analysed]")
                    st.caption(c.get("message", ""))
                    continue
                sc = c["score"]
                color = LABEL_COLOR[sc["label"]]
                st.markdown(f"### {sc['percent']:.0f}%  :{color}[{sc['label']}]")
                st.progress(min(int(round(sc["percent"])), 100))
                st.write(one_liner(c["results"]))
                if inspector and c.get("quick"):
                    st.caption(f'Quick rank #{c["quick"]["rank"]} · similarity {c["quick"]["score"]:.3f}')


def render_overview(ordered, checklist_rows, waiting_name):
    core_total = sum(r["importance"] in CORE for r in checklist_rows)
    nice_total = sum(r["importance"] in NICE for r in checklist_rows)
    st.subheader("At a glance (all CVs)")
    rows = []
    for c in ordered:
        if c["status"] != "ok":
            continue
        results = c["results"]
        check = VERIFIED
        if c.get("auto"):
            check = "Automatic · AI check running now" if c["file"] == waiting_name else "Automatic"
        rows.append({"Candidate": display_name(c["file"]), "Check": check,
                     "Score": f"{c['score']['percent']:.0f}%",
                     f"Core requirements ({core_total})": count_text(results, CORE),
                     f"Nice to have ({nice_total})": count_text(results, NICE),
                     "Biggest gap": ", ".join(biggest_gaps(results)) or "None"})
    st.dataframe(rows, hide_index=True, use_container_width=True)


def render_explanations(ranked, cv_bytes):
    st.subheader("Why each candidate got this score")
    for c in ranked:
        if c["status"] != "ok":
            continue
        sc = c["score"]
        with card():
            left, right = st.columns([5, 1])
            with left:
                color = LABEL_COLOR[sc["label"]]
                st.markdown(f"**{display_name(c['file'])}** · **{sc['percent']:.0f}%** · :{color}[{sc['label']}]")
            with right:
                if c["file"] in cv_bytes:
                    st.download_button("Open CV", cv_bytes[c["file"]], file_name=c["file"],
                                       key=f"open-{c['id']}")
            st.write(explanation(c["results"], sc))

            with st.expander("Show evidence"):
                st.dataframe(evidence_rows(c["results"]), hide_index=True, use_container_width=True)

            if inspector:
                st.caption(f'{sc["earned"]:g} of {sc["possible"]} weighted points · '
                           f'judging took {c["seconds"]:.0f} s')
                st.caption("Old template explanation: " + explain(c["results"], sc).replace("\n\n", " "))
                with st.expander("Extracted CV text"):
                    st.text(c["text"])
                with st.expander("CV text after personal-detail redaction (what the model saw)"):
                    st.text(c["redacted"])
                with st.expander("Raw model output"):
                    st.code(c["raw"], language="json")


def render_automatic(auto_list, cv_bytes, waiting_name):
    """Automatic reports: one expander per CV (closed), best score first."""
    if not auto_list:
        return
    st.subheader(f"Automatic reports ({len(auto_list)})")
    st.caption("Made in seconds from the evidence search and the same code rules, without the AI. "
               "Good for a first look; less reliable than an AI-verified check. "
               "\"Likely met\" and \"possibly met\" are estimates. When the background check finishes "
               "a CV, it moves up to the AI-verified ranking.")
    for c in auto_list:
        sc = c["score"]
        running = "  ⏳ AI check running" if c["file"] == waiting_name else ""
        with st.expander(f"{display_name(c['file'])} · {sc['percent']:.0f}% · {sc['label']} (automatic){running}"):
            st.write(explanation(c["results"], sc))
            st.dataframe(evidence_rows(c["results"]), hide_index=True, use_container_width=True)
            if c["file"] in cv_bytes:
                st.download_button("Open CV", cv_bytes[c["file"]], file_name=c["file"], key=f"open-{c['id']}")


def render_background_status(analysis):
    """Progress of the background check. Refreshes itself every few seconds and redraws the
    whole page when new AI-verified results are in (if "Update results automatically" is on)."""
    keys = [c["key"] for c in analysis["candidates"] if c.get("key") and c.get("background")]
    if not keys:
        return
    state = WORKER.state(keys)
    total = len(keys)
    if state["waiting"] or state["current"]:
        eta = ""
        if state["per_cv"]:
            left = state["waiting"] + (1 if state["current"] else 0)
            eta = f" · about {state['per_cv'] * left / 60:.0f} min left"
        st.info(f"Background AI check: {state['done']} of {total} done{eta}. "
                f"Now checking: {display_name(state['current']) if state['current'] else '…'}. "
                "You can keep working; results move up as they finish.")
        st.progress(state["done"] / total)
    elif state["done"] + state["failed"] >= total:
        st.success(f"Background AI check finished: all {state['done']} other CVs are AI-verified."
                   + (f" {state['failed']} could not be checked." if state["failed"] else ""))
    else:
        st.caption(f"Background AI check stopped: {state['done']} of {total} done.")
    seen = st.session_state.get("bg_seen", 0)
    if live_updates and state["done"] > seen:
        st.session_state["bg_seen"] = state["done"]
        if apply_background_results(analysis):
            try:
                save_analysis(analysis, {})
            except OSError:
                pass
            st.rerun()


if hasattr(st, "fragment"):                      # Streamlit 1.37+: refresh this part on its own
    render_background_status = st.fragment(run_every=5)(render_background_status)


def render_results(analysis, cv_bytes):
    apply_background_results(analysis)
    candidates = analysis["candidates"]
    verified = sorted((c for c in candidates if c["status"] == "ok" and not c.get("auto")),
                      key=lambda c: -c["score"]["percent"])
    automatic = sorted((c for c in candidates if c["status"] == "ok" and c.get("auto")),
                       key=lambda c: -c["score"]["percent"])
    not_analysed = [c for c in candidates if c["status"] != "ok"]
    rows = analysis["checklist_rows"]
    core_total = sum(r["importance"] in CORE for r in rows)
    nice_total = sum(r["importance"] in NICE for r in rows)

    st.divider()
    heading, actions = st.columns([4, 1])
    with heading:
        st.caption("JOB")
        st.header(job_title(analysis["jd_text"]))
        st.write(f"{len(candidates)} CVs · {len(verified)} AI-verified · {len(automatic)} automatic reports"
                 + (f" · {len(not_analysed)} not analysed" if not_analysed else "")
                 + f" · {core_total + nice_total} requirements scored "
                 f"({core_total} core, {nice_total} nice to have)")
    with actions:
        export_buttons(verified + automatic + not_analysed)
        if WORKER.state([c["key"] for c in automatic if c.get("key")])["waiting"]:
            if st.button("Stop background check"):
                WORKER.stop()
                st.rerun()

    render_background_status(analysis)
    current = WORKER.state([])["current"]
    render_ranking(verified + not_analysed)
    render_overview(verified + automatic, rows, current)
    render_explanations(verified, cv_bytes)
    render_automatic(automatic, cv_bytes, current)

    with st.expander("Requirements used for this job"):
        if inspector:
            st.caption(f'Checklist step took {analysis["checklist_seconds"]:.0f} s '
                       "(created once per job description, then reused).")
            st.dataframe(rows, hide_index=True)
        else:
            st.dataframe([dict(Requirement=r["requirement"], Importance=IMPORTANCE[r["importance"]])
                          for r in rows], hide_index=True, use_container_width=True)
    if inspector:
        with st.expander("Job description text"):
            st.text(analysis["jd_text"])

    st.caption("AI-assisted screening. Each result quotes the CV line it is based on. "
               "Automatic reports are estimates without the AI. A person makes the final decision.")


# ------------------------------------------------------------------ input

st.title("CV Review")
st.caption("Runs on this computer · no CV text leaves it")

if os.path.exists(os.path.join(SAVE_DIR, "analysis.json")):
    if st.sidebar.button("Load last results"):
        st.session_state["analysis"], st.session_state["cv_bytes"] = load_analysis()

jd_source = st.radio(
    "How would you like to add the job description?",
    ["Paste text", "Upload a file"],
)

if jd_source == "Paste text":
    jd_text = st.text_area("Job description")
    has_jd = bool(jd_text.strip())
else:
    jd_file = st.file_uploader("Job description file", type=file_types)
    has_jd = jd_file is not None

cv_files = st.file_uploader("Candidate CVs", type=file_types, accept_multiple_files=True)

top_n, background_on = None, True
if cv_files:
    cv_count = len(cv_files)
    preferred = st.session_state.get("top_n_pref", 10)
    top_n = int(st.number_input(
        "How many of the best CVs should the AI check right away?",
        min_value=1, max_value=cv_count, value=max(1, min(preferred, cv_count)), step=1,
        help="All CVs get a quick ranking and an instant automatic report. This many of the best are "
             "checked by the AI before the results appear (about a minute or more per CV)."))
    st.session_state["top_n_pref"] = top_n
    background_on = st.checkbox("Then keep checking the other CVs with the AI in the background",
                                value=st.session_state.get("background_pref", True),
                                disabled=top_n >= cv_count)
    st.session_state["background_pref"] = background_on
    per_cv = WORKER.state([])["per_cv"]
    timing = (f" About {per_cv * top_n / 60:.0f} min until the results appear "
              f"(about {per_cv:.0f} s per CV on the last runs; CVs already checked are reused).") if per_cv else ""
    st.caption(f"Instant automatic reports for all {cv_count} CVs, AI check of the top {top_n} first."
               + timing)

if st.button("Analyze", type="primary"):
    if not has_jd:
        st.warning("Add a job description to continue.")
        st.stop()
    if not cv_files:
        st.warning("Upload at least one CV to continue.")
        st.stop()

    if jd_source == "Upload a file":
        try:
            jd_text = extract_text(jd_file)
        except ValueError as error:
            st.warning(str(error))
            st.stop()
        except Exception:
            st.error("Could not read the JD file. Please check the document.")
            st.stop()

    if not jd_text.strip():
        st.warning("The job description has no readable text.")
        st.stop()

    try:
        checklist_key = (jd_text, CHECKLIST_VERSION)
        if st.session_state.get("checklist_key") != checklist_key or "checklist_rows" not in st.session_state:
            with st.spinner("Creating the job requirement checklist..."):
                started = time.perf_counter()
                st.session_state["checklist_rows"] = create_jd_checklist(jd_text)
                st.session_state["checklist_seconds"] = time.perf_counter() - started
            st.session_state["checklist_key"] = checklist_key
        checklist_rows = st.session_state["checklist_rows"]

        WORKER.stop()                     # a new analysis replaces the old background list
        bar = st.progress(0.0)
        status = st.empty()

        # 1. read every CV (fast)
        cvs = []
        for number, cv_file in enumerate(cv_files, start=1):
            status.info(f"Reading CV {number} of {len(cv_files)}: {cv_file.name}")
            cvs.append(read_cv(number, cv_file))
        readable = [c for c in cvs if c["status"] == "ready"]
        unreadable = [c for c in cvs if c["status"] != "ready"]
        for c in readable:
            c["key"] = judgment_key(checklist_rows, c["redacted"])

        # 2. quick ranking of all readable CVs (seconds; the vectors are reused later)
        def quick_progress(done, total):
            status.info(f"Quick ranking: CV {done} of {total}")
            bar.progress(done / total)
        ranked_quick = rank_cvs(readable, checklist_rows, on_progress=quick_progress)
        shortlist, rest = ranked_quick[:top_n], ranked_quick[top_n:]

        # 3. instant automatic reports for the rest (about a second each, no Qwen)
        candidates = []
        for number, cv in enumerate(rest, start=1):
            status.info(f"Automatic report {number} of {len(rest)}: {cv['file']}")
            candidates.append(auto_report(cv, checklist_rows))
            bar.progress(number / len(rest))

        # 4. AI check of the top N (the slow part)
        bar.progress(0.0)
        for number, cv in enumerate(shortlist, start=1):
            status.info(f"AI check {number} of {len(shortlist)}: {cv['file']} (this can take a few minutes)")
            candidates.append(judge_cv(cv, checklist_rows))
            bar.progress(number / max(len(shortlist), 1))
        candidates += unreadable
        status.empty()
        bar.empty()

        # 5. the rest goes to the background check, best quick rank first
        if background_on:
            queue = [c for c in candidates if c.get("auto")]
            for c in queue:
                c["background"] = True
            WORKER.replace_queue([(c["key"], checklist_rows, c["redacted"], c["file"]) for c in queue])
        st.session_state["bg_seen"] = 0

    except ConnectionError:
        st.error("Could not connect to Ollama. Make sure it is running.")
        st.stop()
    except ValueError as error:
        st.error(f"Could not create a valid checklist: {error}")
        st.stop()
    except Exception as error:
        st.error(f"Analysis failed: {type(error).__name__}: {error}")
        st.stop()

    st.session_state["analysis"] = dict(
        jd_text=jd_text, checklist_rows=checklist_rows,
        checklist_seconds=st.session_state.get("checklist_seconds", 0), candidates=candidates,
        top_n=top_n)
    st.session_state["cv_bytes"] = {f.name: f.getvalue() for f in cv_files}
    try:
        save_analysis(st.session_state["analysis"], st.session_state["cv_bytes"])
    except OSError:
        st.sidebar.warning("Could not save the results for later.")

# Results are kept in the session, so clicking a button or switching the Inspector view
# redraws the page without running the model again.
if "analysis" in st.session_state:
    render_results(st.session_state["analysis"], st.session_state.get("cv_bytes", {}))

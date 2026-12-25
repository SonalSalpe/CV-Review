# Results files

Everything here comes from **one job** (Key Account Manager, packaging solutions) and **50 fictional CVs** (`test_data/jd6`). The answer key is my own, not a recruiter's. All names are invented. No real CV is included. The explanations are in the main [README](../README.md#results).

| File | What it is |
|---|---|
| `accuracy/ai_check_export_all_50.xlsx` | The app's own Excel export after the AI check of all 50 CVs (Summary and Details sheets). Run on the Linux machine with Docker. |
| `accuracy/score_export.py` | Compares that export with `test_data/jd6/answer_key_jd6.csv`. It prints 429 of 500 (85.8%), and 420 of 478 (87.9%) without the UNSURE rows. Run: `python score_export.py ai_check_export_all_50.xlsx ../../test_data/jd6/answer_key_jd6.csv` |
| `accuracy/auto_check_output.txt` | Printed output of `run_accuracy.py ... --auto` (automatic reports, no Qwen) on the laptop: 305 of 500 (61%). It lists every difference from the key. |
| `ranking/ranking_50_at_a_glance.csv` | The "At a glance" table of the app for the 50 CVs, in ranked order. |
| `ranking/requirements_used.csv` | The checklist the app made for this job. |
| `examples/example_reports_best_and_lowest.xlsx` | Two reports from the export: the best match (100%) and the lowest (26%). |
| `timing/benchmark_laptop_50cv.md` and `.log` | Laptop (GTX 1650, 4 GB): all 50 CVs through the AI check, about 80 minutes. The log has the time of each CV. |
| `timing/benchmark_laptop_quick_run.md` | Laptop: the steps before the AI check, with a fresh checklist and models not yet loaded. Its "Ollama: not reachable" row is only the version lookup failing in that run. Ollama was running, and its version (0.40.24) is in the other laptop file. |
| `timing/benchmark_linux_5cv.md` | Linux machine (Quadro RTX 3000, 6 GB, Docker): the steps before the AI check, and the AI check on 5 CVs with projections. |

The screenshots are in [`docs`](../docs).

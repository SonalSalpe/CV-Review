# CV Review

Explainable CV screening for recruiters. You add one job description and several CVs. For every candidate you get a match percentage, a **Good**, **Medium** or **Weak** label, a short explanation in plain words, and the CV line that each result is based on.

Everything runs on your own computer with local models (through Ollama). No CV text is sent to a cloud service, and no paid API is needed.



## Contents

1. [The task and my rules](#the-task-and-my-rules)
2. [How it works](#how-it-works)
3. [The job checklist](#the-job-checklist)
4. [How the score is built](#how-the-score-is-built)
5. [Running it](#running-it)
6. [Using the app](#using-the-app)
7. [Results](#results)
8. [How long it takes, on two computers](#how-long-it-takes-on-two-computers)
9. [Limitations and what I would do next](#limitations-and-what-i-would-do-next)
10. [Project structure](#project-structure)
11. [Troubleshooting](#troubleshooting)

---

## The task and my rules

A recruiter has many CVs and one job description. The tool should help them decide faster and understand **why** a candidate is a good or a lower match. It should not decide for them.

Before writing code I set myself six rules. Most later decisions follow from them.

1. **Works for any job.** Every fix has to be a general rule, never a patch for one job description.
2. **Explainable.** Every result shows the CV line behind it.
3. **Local.** It runs on a laptop with open models. CVs are personal data, so no external API is used.
4. **Private.** E-mails, phone numbers and profile links are hidden before any model sees the text, and the name is hidden when it is the first line of the CV.
5. **Measured, with a realistic target.** Results are checked against an answer key. The target is 70 to 80% agreement, not 100%.
6. **A person decides.** The tool supports a hiring decision. It does not replace it.



## How it works

```mermaid
flowchart TB
    subgraph row1 [" "]
        direction LR
        A["1 Read<br/>files, hide contact data"] --> B["2 List<br/>checklist from the job description"] --> C["3 Order<br/>quick ranking of all CVs"] --> D["4 Find<br/>best CV lines for each requirement"]
    end
    subgraph row2 [" "]
        direction LR
        E["5 Judge<br/>one requirement at a time"] --> F["6 Check<br/>years, degree, language level, lists"] --> G["7 Score<br/>weighted sum"] --> H["8 Explain<br/>plain words and the CV line"]
    end
    row1 --> row2
    classDef plain fill:none,stroke:#888888
    class A,B,C,D,E,F,G,H plain
    style row1 fill:none,stroke:none
    style row2 fill:none,stroke:none
```

**Where a model is used:**

- **Steps 2 and 5:** the language model (Qwen2.5 7B)
- **Steps 3 and 4:** the embedding model (bge-m3)
- **Steps 1, 6, 7 and 8:** plain code, no model

The language model is used in only two places: to build the checklist (step 2) and to judge one requirement (step 5). The embedding model finds and orders text. Only in the quick automatic reports do its scores stand in for the language model. Everything else is ordinary code. That is the core idea: **the model does what only a language model can do, and code does everything that has to be exact.**

| Step | Who does it | What happens | Why |
|---|---|---|---|
| 1. Read | Python | Reads PDF and DOCX, including two-column layouts and tables. Replaces e-mails, phone numbers and profile links with placeholders. | Scrambled text ruins every later step, and the model should not see personal details. |
| 2. List | Qwen, then Python | Qwen lists the requirements. Python decides how important each one is from the wording ("required", "must", "nice to have") and sets the weight. A safety net adds requirement lines the model skipped. Soft skills are listed but not scored. | Weights must be the same for every CV, so code sets them. |
| 3. Order | bge-m3 and Python | Ranks all CVs by meaning similarity in seconds. | It is only a first preview and decides which CV is checked first. |
| 4. Find | bge-m3 and BM25 | For each requirement, meaning search and word search pick a few CV lines. | A small model judges better on a few lines than on a whole CV. |
| 5. Judge | Qwen2.5 7B | Gets one requirement and a few numbered CV lines. Answers with a status (met, partly met, not found) and line numbers. Never a quote. | One focused question at a time is easier for a 7B model. |
| 6. Check | Python | Looks up the cited lines and applies rules. A skill only named in a list is at most partly met. A certificate is not work experience. Years are counted from dates. Degree level and language level are compared by code. | A small model reads a number and still gets comparisons wrong. Code does not. |
| 7. Score | Python | Full = 1 point, partly = half, not found = 0, times the weight. | Simple enough to follow by hand. |
| 8. Explain | Python | Writes the explanation from the checked results only. | It cannot claim anything the evidence does not show, and it needs no extra model call. |

**Automatic reports.** Checking one CV with Qwen takes about 17 to 96 seconds (see [How long it takes](#how-long-it-takes-on-two-computers)), so with many CVs the recruiter would wait a long time. The app solves this in two steps. It checks the best N CVs with Qwen first. For all the other CVs it makes a quick report in about a second **without Qwen**: it takes the best-matching CV lines from the search scores and applies the same code rules. These reports are marked **Automatic (not AI-verified)**. In the background, Qwen then replaces them one by one with **AI-verified** reports.

I tested this on all 50 CVs. The automatic reports agree with my key on 61% of the checks, against 85.8% for the AI check, and they tend to be too generous (see [Results](#the-results)). So they are a first estimate and not a result.

**What I noticed while building it:**

- **Embeddings alone could not decide.** My first idea was to compare the CV and the job description by meaning. It finds related text, but it cannot tell "did this in a job" from "lists this word". So embeddings only find lines, and a model judges.
- **Keyword lists did not last.** I tried hand-written skill lists early on. They work only for the jobs they were written for, so I dropped them. Every fix since then is a general rule.
- **The prompt is frozen.** I rewrote the prompt once to improve results and the total got worse. Since then I improve results with code checks and keep a change only if my answer keys do not get worse.
- **The explanation is written by code, not by the model.** I chose this on purpose. It cannot invent a claim, it reads the same every time, and it costs no model time.

More detail, the options I considered and did not choose, and the 13 problems I found and fixed: [docs/DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md).

## The job checklist

The checklist is the list of requirements taken from the job description, for example "B2B sales experience", "German at C1 level" or "CRM system". Each row has an importance (required, core, nice to have) and a weight. It is the first thing the app builds.

**Why it exists**

- A job description is free text. The app cannot compare a CV with a page of text and give a clear reason. It can compare a CV with **one requirement** and say met, partly met or not found. The checklist turns the job description into those single questions.
- Every CV is judged against the **same** list. That is what makes candidates comparable.
- Importance and weights are set once from the wording of the job description, so no candidate is scored on a different scale.
- It makes the result explainable: "met 6 of 9 requirements, missing: driving licence" is one line per checklist row.

**Is it ever skipped?** No. Scoring is a sum over checklist rows, so every analysis needs it. It is created **once per job description**: if the same text is analyzed again with the same app version and model, the saved checklist is reused and Qwen is not called again. There is one checklist for the job, not one per CV.

**The checklist is the one step that affects every CV.** Sometimes the model adds a line that is not a requirement or joins two requirements into one, and then every CV is scored with that line. That is why the app shows the checklist (**Requirements used for this job**) next to the results. The recruiter can check this one list in a few seconds and see why the scores look the way they do, without opening each CV by hand.

**What I noticed:**

- **Fixed with a general rule:** on the sales job the model skipped the CRM line and the whole "nice to have" section. Code now checks every line under a requirements-type heading and adds the ones the model skipped.
- **Fixed with a general rule:** "communication skills in English (C1) and German (C1)" was dropped as a soft skill. Language requirements are now never treated as soft skills.
- **Not fixed, written down:** on one DevOps job description the model scored text that is not a requirement a CV can prove (security clearance, "send your CV in English", equal-opportunity text). I did not add a rule for one job description. The 50-CV test shows the same kind of limit (see [Results](#the-results)).

## How the score is built

It is a **weighted sum model**. Each requirement earns full, half or no credit, scaled by its weight. The percentage is the points earned divided by the points possible. Python does this from the checked evidence, never the model.

| | Value |
|---|---|
| Weights | Required 3 · Core 2 · Nice to have 1 · Degree 1 · Soft skills 0 (listed, not scored) |
| Credit | Fully met 1 · Partly met 0.5 · Not found 0 |
| Labels | Good from 70% · Medium from 50% · Weak below 50% |
| Required rule | If a required item is not fully met, a Good label is lowered to Medium. |

A made-up example: 8 weighted points possible, 6 earned, so 6 / 8 = 75%. That would be Good, but if one required item was only partly met, the label becomes Medium.

**The weights and the 70% and 50% limits are starting values that I set by hand. I have not tuned them on real recruiter decisions.** The README says so wherever it matters.

## Running it

I tested this on two computers: a **Windows laptop** (8 GB RAM, GTX 1650 with 4 GB) and a **Linux machine** (31 GB RAM, Quadro RTX 3000 with 6 GB). I ran Option A on the laptop and Option B (Docker) on the Linux machine. What worked where is described below.

### Option A: Python and Ollama (tested)

You need Python 3.11 or newer (I used 3.13) and [Ollama](https://ollama.com/download).

```powershell
ollama pull qwen2.5:7b
ollama pull bge-m3
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

Start Ollama in one terminal and leave it running:

```powershell
ollama serve
```

Start the app in a second terminal:

```powershell
cd app
streamlit run app.py
```

Open the address that Streamlit prints (usually http://localhost:8501). The first model call is slow because the model has to load.

### Option B: Docker Compose

```bash
docker compose up -d --build
docker compose logs -f models        # the first start downloads about 6 GB of models
```

Then open http://localhost:8501. With an NVIDIA GPU:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

There are also `start.sh` and `start.ps1`. Copy `.env.example` to `.env` to change the models or the thresholds.

**What I tested.** I ran Docker on two computers.

- **Linux machine, 31 GB RAM, NVIDIA Quadro RTX 3000 (6 GB).** I started it with `docker compose up -d --build` and `docker compose logs -f models`. It worked. The 50-CV run in the [Results](#results) section was done this way, and Ollama reported the model about 90% on the GPU.
- **My Windows laptop, 8 GB RAM.** The images build and start, but the 7B model was killed (`llama-server process has terminated: signal: killed`). Docker Desktop on Windows gives its Linux side about half of the RAM by default, so it got about 4 GB, and Qwen2.5 7B needs about 6 GB. On the laptop I ran everything with Option A.

For an NVIDIA GPU, the repository includes `docker-compose.gpu.yml` (the command above).

### Settings

These can be set as environment variables (in Docker, through `.env`). The defaults are what I used.

| Setting | Default | What it does |
|---|---|---|
| `LLM_MODEL` | `qwen2.5:7b` | The judging model |
| `EMBED_MODEL` | `bge-m3` | The embedding model |
| `OLLAMA_URL` | `http://localhost:11434` | Where Ollama runs |
| `DATA_DIR` | `.` | Where the checklist cache and the last results are saved |
| `AUTO_FULL` | `0.60` | Meaning-score limit for an automatic "likely met" |
| `AUTO_PARTIAL` | `0.50` | Meaning-score limit for an automatic "possibly met" |

## Using the app

1. **Add the job description.** Paste the text or upload a PDF or DOCX.
2. **Upload the CVs.** PDF or DOCX, as many as you like. Use text-based files. A scanned page cannot be read.
3. **Choose how many CVs the AI checks right away.** All CVs get a quick order and an instant automatic report. The best N (the default is 10) are checked by Qwen before the results appear. You can let Qwen keep checking the others in the background.
4. **Select Analyze.** Each AI check takes about one to two minutes per CV on my laptop, so this is the slow step. Keep one browser tab open and do not edit files while it runs (see [Troubleshooting](#troubleshooting)).
5. **Read the results.** You see the ranking, an "At a glance" table and a short explanation for every candidate. **Show evidence** lists every requirement with the CV line behind it. **Open CV** opens the original file.
6. **Check the checklist.** Open **Requirements used for this job** and compare it with the job description.
7. **Read the report type.** The **Check** column shows **AI-verified** or **Automatic (not AI-verified)**. Read it before you compare percentages.
8. **Export.** **Export results** gives an Excel file with a Summary sheet and a Details sheet. **Load last results** (in the sidebar) reopens the previous review without running the models again.

| | |
|---|---|
| ![Upload screen](docs/screenshot_upload.png) | ![Evidence for one candidate](docs/screenshot_evidence.png) |
| The upload screen. The AI checks the best 5 CVs first and keeps checking the rest in the background. | **Show evidence** for one candidate: every requirement with the CV line behind it. |

The sidebar also has an **Inspector view** (off by default). It shows technical details: weights, what the model said, the years found, the time per CV, the extracted text and the raw model output. I kept it so a reviewer can see exactly what happened.

## Results

I tested the app in two ways: on **50 fictional CVs with one job description**, and on **three real job descriptions with 5 CVs (3 real, 2 fictional)**. The real documents are not in this repository because they contain personal data. Only the totals are shown.

## Part 1: 50 fictional CVs, one job

### The test set

All files are in [`test_data/jd6`](test_data/jd6). All people, companies, e-mails and phone numbers are invented.

- **The job:** Key Account Manager, packaging solutions (`JD6_Sales_Key_Account_Manager.docx`).
- **The CVs:** 50 files (35 DOCX, 15 PDF; 38 in English, 12 in German; 5 layouts). They cover strong matches (8), good matches with one or two gaps (12), tricky cases (10), weak matches (10) and other professions (10).
- **Traps on purpose:** German B2 instead of C1, inside sales only, a CRM named only in the skills list, key accounts claimed only in the profile text, a developer who built a Salesforce integration, and "career fairs" instead of trade fairs.
- **An unreadable file:** `extras/CV_Max_Scanmann_scanned.pdf` is an image with no text. The app should report it as unreadable. There is no OCR.

### My checklist and the app's checklist

In normal use nothing is manual. The recruiter uploads a job description and CVs, clicks Analyze, and reads the result. Nobody writes a checklist or a key.

For testing only, I read the job description myself and chose 10 requirements for my own reference (degree, 3+ years of B2B field sales, new-customer acquisition, key accounts, CRM, German C1, English B2, driving licence, packaging or food industry, trade fairs). I did not write the expected answers by hand for each CV. Instead, a script, `make_test_cvs.py`, creates each fictional CV from a profile (for example "B2B sales for 4 years, CRM in the current job, German B2") and writes the expected answer for each requirement, fully met, partly met or not found, from the same profile. That is the **answer key**, `answer_key_jd6.csv`, with 500 rows (50 candidates × 10 requirements). Because the CV and the key come from the same data, the key matches what is in the CV. It is my own key, not a recruiter's. I did not review all 500 lines one by one. I did read 2 randomly chosen CVs against the key (20 rows) and found no differences.

The app then made its own checklist from the same job description. It also has 10 rows, but they are not the same 10: the app joins "acquiring new customers" and "managing key accounts" into one row, and it adds a row for negotiation skills that is not in my key.

| Requirement the app made | Importance |
|---|---|
| Degree in business administration, engineering or a comparable qualification | Degree (low weight) |
| At least 3 years of experience in B2B field sales | Core |
| Proven track record in acquiring new customers and managing key accounts | Core |
| Fluent German (C1 or higher) | Core |
| Very good English skills (B2 or higher) | Core |
| Valid driving licence (class B) | Core |
| Strong negotiation skills and a confident, customer-oriented manner | Core |
| Experience with a CRM system, ideally Salesforce | Core |
| Knowledge of the packaging or food industry | Nice to have |
| Experience with planning and staffing trade fairs | Nice to have |

![Requirements used for this job](docs/screenshot_checklist.png)

### How the app shows the results

The app puts all 50 candidates in one ranking. Each row has the percentage, the label (Good, Medium or Weak), how many core and nice-to-have requirements are met, and the biggest gap. The best match is Jonas Albers (100%, all requirements met). The lowest is Arjun Mehta (26%).

![The ranking of the 50 CVs](docs/screenshot_ranking.png)

Open a candidate and every requirement shows its result and the CV line behind it. That is how a recruiter sees why a candidate scored high or low.

![Evidence for one candidate](docs/screenshot_evidence.png)

Two complete example reports, the best and the lowest, are in [`results/examples`](results/examples).

### How the scoring and matching works

In simple words, for every CV and every requirement:

1. The app finds the few CV lines that are most likely about the requirement. It searches by meaning and by words, and it also looks at the job lines with dates.
2. Qwen reads only those lines for that one requirement and answers fully met, partly met or not found, with the line numbers it used.
3. Code checks the answer. A skill that is only named in a list counts as partly met, a certificate without work counts as partly met, years are counted from the dates, and language levels are compared with the level asked for.
4. Each requirement gives full, half or no credit, multiplied by its weight, and the sum becomes the percentage and the label (see [How the score is built](#how-the-score-is-built)).

A **check** is one requirement for one CV. If the app's answer is the same as my key's answer, that check is one **agreement**. Some rows are marked UNSURE in the key (22 of 500), because even a person could argue either way, so I also report the numbers without them.

### The results

I ran this on the **Linux machine** (31 GB RAM, 6 GB GPU, Docker). The AI checked the best 5 CVs first and the rest in the background, and in the end all 50 were AI-verified. I did not time that full run. From a timed run of 5 CVs, I estimate about 14 minutes for 50. On my **Windows laptop** (8 GB RAM, 4 GB GPU) the AI check of all 50 CVs took about 80 minutes. All times are in [How long it takes](#how-long-it-takes-on-two-computers).

**On 500 checks, the app gave the same answer as my key 429 times (85.8%).** Without the 22 uncertain checks it is 420 of 478 (87.9%). I call this "agreement with my key", not accuracy: the key is my own and covers one job and these 50 fictional CVs.

- **Most differences are small.** Of the 71 differences, 59 are one step apart (for example "fully met" where my key says "partly met"), and 12 are two steps apart.
- **Some requirements are easy for the app.** It matched my key on 49 of 50 CVs for the driving licence, 48 for German and 46 for trade fairs.
- **The CRM system was the hardest,** with 36 of 50.
- **The order of the candidates follows the expected fit.** The script that makes the CVs also calculates an expected fit for each CV from its expected answers, and puts each CV in a group (strong, good, tricky, weak, other profession) in `overview.csv`. The app's scores follow it closely (correlation 0.96). All 8 strong and all 12 good CVs got the label Good. 9 of the 10 CVs from other professions (chef, nurse and so on) got Weak, and one got Medium. The top 10 has no weak CV and no CV from another profession.

**Quick reports.** For CVs that the AI has not checked yet, the app shows a quick report (see [How it works](#how-it-works)). I ran only this part on the **Windows laptop**: 59 seconds for all 50 CVs. It agrees with my key on 305 of 500 checks (61%), so it is a rough first look that the AI check replaces.

**Run the numbers yourself** (Ollama must be running):

```powershell
cd app
# quick reports only, about 1 minute
python run_accuracy.py ..\test_data\jd6\JD6_Sales_Key_Account_Manager.docx --folder ..\test_data\jd6\cvs --key ..\test_data\jd6\answer_key_jd6.csv --auto
# AI check: run the app on the same files, export the results, then
python ..\results\accuracy\score_export.py <the exported .xlsx> ..\test_data\jd6\answer_key_jd6.csv
```

The saved outputs are in [`results`](results). The problems this run showed are in [Limitations](#limitations-and-what-i-would-do-next).

## Part 2: real CVs and real job descriptions

Before the 50-CV set I tested on three real job descriptions with the same 5 CVs: 3 real CVs and 2 fictional ones (one strong, one from another profession). For each job there is an answer key with the expected result per CV and requirement (fully met, partly met or not found), and I compared the app with it. I made **no job-specific changes** to the code. One check is one requirement for one CV.

| Job tested | Agreements | Checks | Agreement |
|---|---:|---:|---:|
| Full-stack development and generative AI | 47 | 55 | 85.5% |
| Machine learning engineering | 29 | 40 | 72.5% |
| Accounting | 27 | 30 | 90.0% |
| **All three** | **103** | **125** | **82.4%** |

For example, the checklist the app made for the full-stack job:

<details>
<summary>The 19 requirements the app made for the full-stack and generative AI job</summary>

| Requirement |
|---|
| Bachelor's degree in Computer Science, Software Engineering |
| 2+ years of professional experience in software or full stack development |
| Hands on experience using AI and Generative AI tools in application development |
| Experience designing and deploying Generative AI agents or AI powered features |
| Front end frameworks such as React, Angular, or Vue.js |
| Backend/API development experience with Python, .NET Core, Node.js |
| SQL and NoSQL databases (e.g. SQL Server, Cosmos DB) |
| Containers and container orchestration |
| Azure or other major cloud platforms |
| REST APIs, microservices, and DevOps practices |
| Fluency in German and English |
| Experience leading or mentoring development teams |
| Azure OpenAI, Copilot, AI orchestration frameworks, or agent frameworks |
| CI/CD pipelines and cloud native architectures |
| Consulting or customer facing project delivery |
| What Sets You Apart |
| Interest in applying AI to real world business problems |
| Ability to explain complex technical topics in a clear and structured way |
| Comfortable working in multidisciplinary and international teams |

</details>

In the machine learning job, 10 of the 40 labels were uncertain, and on the other 30 the app agreed 25 times. These are the jobs I developed against, so they are not a test on unseen data. One real PDF delivered its letters separated by spaces ("E D U C A T I O N"), so I added a general rule that joins such letters and checked that the other CVs stayed the same.

I also did two checks without an answer key, by reading the results myself: the same machine learning job with four real CVs (two of them not in the 5-CV set), where about eight in ten requirement results matched my reading but the best candidate was ranked second, and a DevOps job with one real CV, where the checklist contained text that is not a requirement. Both are described in [docs/DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md#8-how-i-tested-and-what-i-found).

## How long it takes, on two computers

I timed the same model, the same code and the same 50 fictional CVs on two computers, with `app/benchmark.py`. I ran everything on my laptop, which has a small GPU, so the 7B model is slow there. I then ran the same model and the same code on a stronger machine to see whether the slowness is hardware. The model is the same on both, so a slow answer on the laptop is a hardware limit and not a reason to change the model.

| | Laptop | Linux machine |
|---|---|---|
| Operating system | Windows 11 | Linux |
| CPU | 8 cores | Intel i7-10850H, 6 cores and 12 threads |
| RAM | 8 GB | 31 GB |
| GPU | GTX 1650, 4 GB | Quadro RTX 3000, 6 GB |
| How I ran it | `ollama serve` and Streamlit | Docker Compose |
| Qwen2.5 7B on the GPU | about 45% (the rest on the CPU) | about 90% |

**50 CVs, 10 requirements: time on each computer**

| Step | Laptop | Linux machine |
|---|---:|---:|
| 1. Checklist from the job description (once per job, then saved) | 225 s | 0 s (saved copy) |
| 2. Read the CVs and hide personal details | 1 s | 0.5 s |
| 3. Quick ranking | 56 s (182 s the first time) | 88 s |
| 4. Automatic reports | 2 s | 0.8 s |
| 5. AI check of the first 5 CVs | 552 s | 189 s |
| 5. AI check, time per CV (median) | 96 s | 17 s |
| 5. AI check of all 50 CVs | 4,790 s (about 80 minutes) | about 14 minutes (projected from the 5-CV run) |

The two runs differ in one detail: the saved checklist on the laptop had 9 scored requirements and the one on the Linux machine had 10, so the Linux machine did slightly more work per CV. The laptop figures for 50 CVs were measured. The Linux 50-CV figure is a projection from the median time per CV. The full run on that machine finished with all 50 CVs AI-verified, but I did not time it. The Linux machine was about 5.6 times faster per CV. The 6 GB card holds more of the model than the 4 GB card, which is the most likely reason, but I did not test that separately.

The raw files are in [`results/timing`](results/timing).

## Limitations and what I would do next

- **The 7B model makes mistakes.** It can miss work described in different words, read a requirement too strictly, or be too generous with a requirement that bundles several things.
- **The checklist can be wrong,** and then every CV is affected. That is why the app shows it next to the results.
- **The weights and the 70% and 50% limits are untuned.** They are starting values.
- **The automatic reports are too generous.** They agree with my key 61% of the time, and 168 of the 195 differences give more credit than the key. They are labelled as estimates, and the limits behind them are untuned.
- **The quick order is only a preview.** Only 4 of the final top 10 were in the quick top 10, so a good CV can be placed low until the AI check reaches it.
- **Years of experience** are counted from dates in the CV, for the whole work history and not for one skill. A candidate with 1.5 years of B2B sales and about 5 years of work in total can be rated as meeting "3 years of B2B sales". Inside sales and field sales are not separated well. A job line that contains the word "School" (for example a teacher) is read as education, so its years are not counted. The test data includes this case.
- **The ranking can be wrong even when most rows look fine.** On a real machine learning job, the best candidate was ranked second: her master's degree was rated "partly met" and some requirements were judged too strictly, so the errors landed on one person. This is why the ranking is checked separately.
- **The CRM was the requirement missed most often** (14 of 50 on the test), usually when the CRM is named inside a job line.
- **The checklist for the test job** joined two requirements into one row and scored a negotiation row that my key does not cover, so the test does not check everything the app scores.
- **Scanned PDFs are not read.** There is no OCR.
- **Language levels and month names are only checked by code when they are written in English.** In a German CV, "Deutsch (B2)" can be rated too high for a C1 requirement, and a date like "März 2020" is not counted as work time.
- **The app has no login.** CVs are personal data, so it should only run on your own computer or a trusted internal network.
- **Background results are kept in memory,** so they are lost when the app restarts.
- **Speed:** about 80 minutes for 50 CVs with the AI check on my laptop, and a projected 14 minutes on a machine with a 6 GB GPU.
- **Bias is not tested,** and neither are CVs with hidden instructions. The design limits the damage (the model sees only a few lines for one requirement and answers with a status and line numbers), but that is not tested.
- **One job at a time.** A saved job list and a "CVs × jobs" view would be the next feature.

**Next:** a real recruiter labels a few CVs and I compare. I tune the weights and the 70% and 50% limits on those decisions. I tune the limits of the automatic reports first on the 50-CV test data, then on real recruiter decisions. I filter employer text (equal opportunity, security clearance) in the checklist step. I test for bias and hidden instructions. I try a larger model on a larger GPU.

I set the requirements and the rules, ran everything myself on two computers, tested it, and decided what to keep. More about the decisions in [docs/DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md).

## Project structure

```
app/
  app.py              the Streamlit screen and the flow of the steps
  text_extraction.py  1. PDF and DOCX to text (two-column PDFs, tables)
  redaction.py        1. hides e-mails, phone numbers and profile links
  jd_checklist.py     2. job description to checklist (Qwen, then code sets weights; cached)
  shortlist.py        3. quick ranking of all CVs
  retrieval.py        4. finds CV lines: bge-m3 meaning search plus BM25 word search
  judging.py          5-6. Qwen judges one requirement; code checks; automatic report
  cv_judging.py       shared rules: years from dates, degree and language levels
  scoring.py          7. weighted score, labels, required rule
  ui_text.py          8. the explanation text for the recruiter
  background.py       background AI check of the remaining CVs
  run_accuracy.py, check_accuracy.py   compare with an answer key
  benchmark.py        times every step and records the hardware
  show_checklist.py, try_retrieval.py, try_judging.py   look at one step on its own
test_data/jd6/        the job description, 50 fictional CVs, the answer key, the generator script
results/              timing files, saved test output, example reports
docs/                 DESIGN_DECISIONS.md, screenshots
Dockerfile, docker-compose.yml, docker-compose.gpu.yml, .env.example, start.sh, start.ps1
```

Most modules have a self-test that needs no model, for example `python judging.py` in the `app` folder. It prints a pass message.


## Troubleshooting

**"Could not connect to Ollama."** Ollama is not running. Start it with `ollama serve` and keep that terminal open.

**The first CV is very slow.** The model has to load into memory first. Later CVs are faster.

**The progress bar disappeared, or the page started again.** The analysis runs inside the Analyze click. Saving a file, opening a second tab or a browser refresh can restart the page and stop the run. Keep one tab open, do not edit files while it runs, and leave the computer awake for long runs. A review is saved to disk when the analysis finishes, so a run that is stopped halfway has nothing to reload.

**A PDF is reported as unreadable.** It is probably a scan (an image). There is no OCR. Use a text-based PDF or a DOCX.

**The results look wrong for all CVs.** Open **Requirements used for this job** and compare the checklist with the job description. A wrong or missing row affects every CV.

**`python benchmark.py` or `run_accuracy.py` cannot find files.** Run them from the `app` folder (`cd app`) and give the paths relative to it.

**Docker: "Docker Desktop is not running" or the daemon cannot be reached.** Start Docker Desktop and check `docker version`.

**Docker: "port is already allocated" (8501).** An old container is still running. Stop it with `docker stop <name>`, or find it with `docker ps`.

**Docker: `llama-server process has terminated: signal: killed`.** The model ran out of memory. This is what happened on my 8 GB laptop, where Docker got about 4 GB. Give Docker more memory (a `.wslconfig` file with `memory=` for WSL2), or run the app natively with Option A. Qwen2.5 7B needs about 6 GB.

**Docker: the benchmark cannot find the CV folder.** The files must be copied into the container first (`docker compose cp ...`). See the top of `app/benchmark.py`.

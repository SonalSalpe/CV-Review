### Benchmark (2026-12-19)

**System**

| | |
|---|---|
| OS | Linux 7.0.0-44-generic |
| Python | 3.11.18 |
| CPU | Intel(R) Core(TM) i7-10850H CPU @ 2.70GHz |
| CPU cores | 12 |
| RAM | 31 GB |
| GPU | none visible to this process (Ollama may still use one, see below) |
| Ollama | 0.40.22 |
| LLM | qwen2.5:7b |
| Embedding model | bge-m3 |
| Placement: qwen2.5:7b | 90% GPU / 10% CPU |

**Run:** 50 CVs, 10 requirements

| Step | CVs | Total | Per CV | Note |
|---|---|---|---|---|
| 1. Checklist from the JD (Qwen) | - | 0.0 s | - | from cache: delete .checklist_cache to time a fresh run |
| 2. Read + redact | 50 | 0.5 s | 0.0 s |  |
| 3. Quick ranking (bge-m3) | 50 | 88.1 s | 1.8 s | includes embedding every CV line once |
| 4. Automatic reports (no LLM) | 50 | 0.8 s | 0.0 s | embeddings already cached |
| 5. AI check (Qwen) | 5 | 189.3 s | 37.9 s | 10 scored requirements, one call each; first CV includes model loading |

**AI check per CV:** median 17 s (min 15 s, max 2 min). Projection:
- 50 CVs: every CV AI-checked takes about 14 min. With the shortlist (top 10 AI-checked, the rest automatic), first results after about 4 min; the background check finishes the rest after about 14 min in total.
- 100 CVs: every CV AI-checked takes about 28 min. With the shortlist (top 10 AI-checked, the rest automatic), first results after about 6 min; the background check finishes the rest after about 28 min in total.

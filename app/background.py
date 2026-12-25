"""Background AI check: Qwen keeps judging the CVs outside the top N while the recruiter works.
"""
import threading
import time
from collections import deque

from judging import judge_and_check
from scoring import explain, score_cv


class BackgroundJudge:
    def __init__(self):
        self.lock = threading.Lock()
        self.queue = deque()          # (key, checklist_rows, cv_text, file name)
        self.results = {}             # key -> outcome dict (status ok, results, score, ...)
        self.errors = {}              # key -> message
        self.current = None           # file name being judged now
        self.seconds = deque(maxlen=20)
        self._thread = None

    # ---- called by the app
    def judge_now(self, key, checklist_rows, cv_text):
        """Judge in the calling thread (used for the top N). Reuses a finished result."""
        with self.lock:
            if key in self.results:
                return self.results[key], True
        outcome = self._judge(checklist_rows, cv_text)
        with self.lock:
            self.results[key] = outcome
        return outcome, False

    def replace_queue(self, items):
        """New analysis: forget the old waiting list, queue these (best first). Finished results stay."""
        with self.lock:
            self.queue.clear()
            for key, rows, text, name in items:
                if key not in self.results:
                    self.errors.pop(key, None)
                    self.queue.append((key, rows, text, name))
            if self.queue and (self._thread is None or not self._thread.is_alive()):
                self._thread = threading.Thread(target=self._run, name="background-judge", daemon=True)
                self._thread.start()

    def stop(self):
        with self.lock:
            self.queue.clear()

    def state(self, keys):
        """Counts for the given CVs: done, waiting, failed, and the file being judged now."""
        with self.lock:
            waiting = {item[0] for item in self.queue}
            return dict(done=sum(k in self.results for k in keys),
                        waiting=sum(k in waiting for k in keys),
                        failed=sum(k in self.errors for k in keys),
                        current=self.current,
                        per_cv=(sum(self.seconds) / len(self.seconds)) if self.seconds else None)

    def result(self, key):
        with self.lock:
            return self.results.get(key)

    # ---- worker
    def _judge(self, checklist_rows, cv_text):
        started = time.perf_counter()
        results, raw = judge_and_check(checklist_rows, cv_text)
        seconds = time.perf_counter() - started
        with self.lock:
            self.seconds.append(seconds)
        sc = score_cv(results)
        return dict(status="ok", results=results, score=sc, explanation=explain(results, sc),
                    seconds=seconds, raw=raw, auto=False)

    def _run(self):
        while True:
            with self.lock:
                if not self.queue:
                    self.current = None
                    return
                key, rows, text, name = self.queue.popleft()
                if key in self.results:
                    continue
                self.current = name
            try:
                outcome = self._judge(rows, text)
                with self.lock:
                    self.results[key] = outcome
            except ConnectionError:
                with self.lock:              # Ollama is down: keep the CV, try again shortly
                    self.queue.appendleft((key, rows, text, name))
                    self.current = None
                time.sleep(15)
            except Exception as error:
                with self.lock:
                    self.errors[key] = f"{type(error).__name__}: {error}"


WORKER = BackgroundJudge()           # one per app process, shared by all browser tabs

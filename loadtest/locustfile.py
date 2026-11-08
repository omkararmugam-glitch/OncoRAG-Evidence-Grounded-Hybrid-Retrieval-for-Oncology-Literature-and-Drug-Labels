"""
Load profile for /retrieve and /query.

Run against `loadtest/serve_mocked.py`, never against a server with a live
language model - see that file for why.

    locust -f loadtest/locustfile.py --host http://127.0.0.1:8001 \
           --headless -u 10 -r 10 -t 60s --csv results/load_10

The brief asks for p50/p95/p99 and error rate at 1, 5 and 10 concurrent users
for both endpoints, plus peak memory. `loadtest/run_load_test.py` drives those
six runs and collects the memory, because doing it by hand produces six CSVs
nobody can line up afterwards.

THE QUESTIONS ARE REAL AND VARIED. A load test that hammers one question
measures the cache, not the service. These are 20 questions spread across
tiers and cancer types, picked at random per request, and the client sends
`bypass_cache: true` on /query so that every request does the full retrieval
and generation path. Measuring cache hits would report the latency of a
dictionary lookup.
"""

from __future__ import annotations

import random

from locust import FastHttpUser, between, events, task

QUESTIONS = [
    "What are the symptoms of breast cancer?",
    "How is non-small cell lung cancer staged?",
    "What is the Gleason score in prostate cancer?",
    "What are the side effects of tamoxifen?",
    "How is colorectal cancer screened for?",
    "What is a BRCA1 mutation?",
    "What is immunotherapy for melanoma?",
    "How is acute myeloid leukemia classified?",
    "What is multiple myeloma?",
    "What are the prognostic factors in Hodgkin lymphoma?",
    "What does the label state about trastuzumab cardiotoxicity?",
    "What is the role of surgical resection in pancreatic cancer?",
    "How is ovarian cancer diagnosed?",
    "What is glioblastoma?",
    "What are the risk factors for gastric cancer?",
    "How is hepatocellular carcinoma treated?",
    "What is a sarcoma?",
    "What eligibility criteria do trials list for glioblastoma?",
    "What does research report about pembrolizumab in bladder cancer?",
    "What is cancer staging?",
]

RETRIEVE_METHODS = ["hybrid_rerank", "hybrid", "bm25", "vector"]


class RetrieveUser(FastHttpUser):
    """Retrieval only. No language model in the path at all.

    This is the endpoint the Compare page uses, and it is the one that can
    take real traffic: it costs CPU and nothing else.
    """

    weight = 1
    wait_time = between(0.1, 0.5)

    @task
    def retrieve(self) -> None:
        self.client.post(
            "/api/v1/retrieve",
            json={
                "question": random.choice(QUESTIONS),
                "method": random.choice(RETRIEVE_METHODS),
                "top_k": 10,
            },
            name="/api/v1/retrieve",
        )


class QueryUser(FastHttpUser):
    """The full pipeline with a mocked generation step."""

    weight = 1
    wait_time = between(0.1, 0.5)

    @task
    def query(self) -> None:
        self.client.post(
            "/api/v1/query",
            json={"question": random.choice(QUESTIONS), "bypass_cache": True},
            name="/api/v1/query",
        )


@events.quitting.add_listener
def _(environment, **_kwargs) -> None:
    """Report a 503 as a SHED REQUEST, not as a failure.

    This matters for reading the results honestly. The service is designed to
    return 503 with Retry-After when the bounded executor is full - that is
    load shedding working, not an error. Counting it as a failure would make
    correct behaviour look like a fault; ignoring it entirely would hide how
    much load was refused. So it is counted separately and printed.
    """
    stats = environment.stats
    shed = 0
    for entry in stats.errors.values():
        if "503" in str(entry.error):
            shed += entry.occurrences
    print(f"[loadtest] requests shed with 503 (load shedding, not errors): {shed}")

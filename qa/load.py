import json
import os
from datetime import datetime, timezone
from pathlib import Path

from locust import HttpUser, between, events, task

state = json.loads(Path("/state/session").read_text())


class Reader(HttpUser):
    host = "http://api:8000"
    wait_time = between(0.2, 0.5)

    def on_start(self):
        with self.client.post(
            state["deliveries"].pop(), name="delivery", catch_response=True,
            headers={"Authorization": "Bearer " + os.environ["QA_TOKEN"]},
            json={"type": "delivered", "amount_cop": 100,
                  "occurred_at": datetime.now(timezone.utc).isoformat()},
        ) as response:
            if response.status_code != 201:
                response.failure("delivery was not recorded")

    @task
    def journey(self):
        self.client.get("/v1/public/summary")
        self.client.get("/v1/me/supports/" + state["case"], name="holder",
                        headers={"Authorization": "Bearer " + state["token"]})
        self.client.get("/v1/supports", headers={"Authorization": "Bearer " + os.environ["QA_TOKEN"]})


@events.quitting.add_listener
def gate(environment, **kwargs):
    stats = environment.stats.entries.values()
    if len(stats) != 4 or any(s.num_failures or s.num_requests < 20 or
                              s.get_response_time_percentile(.95) >= 500 for s in stats):
        environment.process_exit_code = 1

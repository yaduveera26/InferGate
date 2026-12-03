import random
import uuid

from locust import HttpUser, task, between


class InferenceUser(HttpUser):

    wait_time = between(0.1, 0.5)

    prompts = [
        "Explain Redis.",
        "Explain Kubernetes.",
        "What is Docker?",
        "Explain asynchronous programming.",
        "What is distributed computing?"
    ]

    @task(7)
    def repeated_prompt(self):

        self.client.post(
            "/generate",
            json={
                "prompt": random.choice(
                    self.prompts
                ),
                "max_tokens": 32
            },
            name="/generate/repeated"
        )

    @task(3)
    def unique_prompt(self):

        self.client.post(
            "/generate",
            json={
                "prompt": (
                    f"{uuid.uuid4()} "
                    "Explain caching."
                ),
                "max_tokens": 32
            },
            name="/generate/unique"
        )
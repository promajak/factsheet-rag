"""Small client for the local Ollama HTTP API, using only the standard library."""

import json
import math
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


class Ollama:
    def __init__(self, config):
        self.config = config
        host = config.host.rstrip("/")
        self.host = host if "://" in host else "http://" + host
        self.http = build_opener(ProxyHandler({}))

    def request(self, route, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        req = Request(
            self.host + route, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with self.http.open(req, timeout=240) as response:
                return json.load(response)
        except HTTPError as e:
            detail = e.read(1200).decode(errors="replace")
            raise RuntimeError(
                f"Ollama {route}: HTTP {e.code} {detail}. Check 'ollama list'."
            ) from e
        except (TimeoutError, URLError) as e:
            raise RuntimeError(
                f"Cannot reach Ollama at {self.host}. Start Ollama and check OLLAMA_HOST. {e}"
            ) from e

    def digest(self, model):
        name = model if ":" in model.rsplit("/", 1)[-1] else model + ":latest"
        for item in self.request("/api/tags")["models"]:
            if item["name"] == name:
                return item["digest"]
        raise ValueError(f"Missing Ollama model. Run: ollama pull {model}")

    def embed(self, texts, release=False):
        response = self.request(
            "/api/embed",
            {
                "model": self.config.embed_model,
                "input": texts,
                "truncate": True,
                "keep_alive": 0 if release else "1m",
                "options": {"num_thread": 4},
            },
        )
        vectors = response["embeddings"]
        if len(vectors) != len(texts):
            raise ValueError("Ollama returned an incomplete embedding batch")
        for vector in vectors:
            norm = math.sqrt(sum(x * x for x in vector))
            if not math.isfinite(norm) or norm == 0:
                raise ValueError("Invalid embedding")
            yield [value / norm for value in vector]

    def unload_embedder(self):
        self.request(
            "/api/generate", {"model": self.config.embed_model, "keep_alive": 0}
        )

    def generate(self, system, prompt, schema):
        response = self.request(
            "/api/chat",
            {
                "model": self.config.chat_model,
                "stream": False,
                "keep_alive": 0,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "format": schema,
                "options": {
                    "temperature": 0,
                    "seed": 7,
                    "num_ctx": self.config.context_size,
                    "num_predict": 210,
                    "num_thread": 4,
                },
            },
        )
        try:
            return json.loads(response["message"]["content"])
        except (KeyError, ValueError) as e:
            raise ValueError("Ollama returned invalid structured output") from e

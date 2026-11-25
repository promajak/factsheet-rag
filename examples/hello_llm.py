"""Check the configured local model. From the project root: python -m examples.hello_llm"""

from rag.config import Config
from rag.ollama import Ollama

if __name__ == "__main__":
    client = Ollama(Config())
    print(
        client.request(
            "/api/chat",
            {
                "model": client.config.chat_model,
                "stream": False,
                "keep_alive": 0,
                "options": {"num_ctx": client.config.context_size},
                "messages": [
                    {
                        "role": "user",
                        "content": "In one sentence, what is an expense ratio?",
                    }
                ],
            },
        )["message"]["content"]
    )

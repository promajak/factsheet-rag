import ollama

response = ollama.chat(
    model="llama3.2",
    messages=[{"role": "user", "content": "In one sentence, what is an expense ratio?"}],
)

print(response["message"]["content"])
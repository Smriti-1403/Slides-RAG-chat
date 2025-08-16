
# import os, json, argparse
# from typing import List
# import gradio as gr
# import requests

# # Embeddings & index
# from sentence_transformers import SentenceTransformer
# import faiss
# import numpy as np

# USE_OLLAMA = True
# OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
# OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral:instruct")  # Change this if using a different model

# def ollama_chat(system_prompt, user_prompt, model=OLLAMA_MODEL):
#     """
#     Make a chat completion request to the local Ollama server.
#     """
#     endpoint = OLLAMA_BASE_URL.rstrip("/") + "/api/chat"
#     payload = {
#         "model": model,
#         "messages": [
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": user_prompt}
#         ]
#     }
#     resp = requests.post(endpoint, json=payload, timeout=80)
#     resp.raise_for_status()
#     return resp.json()["message"]["content"]

# def gen_answer(query: str, docs: List[str], indices: List[int]) -> str:
#     context_blocks = []
#     for i in indices:
#         if i is None or i < 0 or i >= len(docs):
#             continue
#         context_blocks.append(f"[Slide {i+1}] {docs[i]}")
#     context = "\n\n".join(context_blocks) if context_blocks else "(no context)"
#     if USE_OLLAMA:
#         sys_prompt = (
#             "You are a helpful assistant answering questions strictly using the provided slide excerpts. "
#             "Cite slide numbers inline like [Slide 3] when you use them. If the answer is not present, say so."
#             "You are a helpful assistant answering questions strictly using the provided document excerpts. Only answer from the context below and cite slide numbers."
#         )
#         try:
#             reply = ollama_chat(sys_prompt, f"Question: {query}\n\nContext:\n{context}")
#             return reply.strip()
#         except Exception as e:
#             print("Ollama error:", e)
#     # Fallback: Extractive
#     bullet_points = "\n".join([f"- {b}" for b in context_blocks]) if context_blocks else "- No relevant text found."
#     return f"I couldn't use a generative model, so here are the most relevant snippets:\n\n{bullet_points}"

# # # Optional LLM (OpenAI) for answer generation
# # USE_OPENAI = bool(os.getenv("OPENAI_API_KEY"))
# # oai_client = None
# # OAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
# # if USE_OPENAI:
# #     try:
# #         from openai import OpenAI
# #         oai_client = OpenAI()
# #     except Exception as e:
# #         print("OpenAI SDK not usable, falling back to extractive answers:", e)
# #         USE_OPENAI = False

# def load_slides(slides_json_path: str):
#     with open(slides_json_path, "r", encoding="utf-8") as f:
#         data = json.load(f)
#     slides = data.get("slides", [])
#     docs = []
#     metas = []
#     for s in slides:
#         text = (s.get("text") or "").strip()
#         if not text:
#             text = f"(No caption extracted for slide {s.get('index', '?')}. Describe the visual.)"
#         docs.append(text)
#         metas.append({"index": s.get("index"), "image": s.get("src")})
#     return docs, metas, data

# def build_index(docs: List[str]):
#     model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
#     emb = model.encode(docs, normalize_embeddings=True, convert_to_numpy=True).astype("float32")
#     dim = emb.shape[1]
#     index = faiss.IndexFlatIP(dim)  # cosine via normalized dot-product
#     index.add(emb)
#     return index, emb, model

# def retrieve(query: str, index, model, k=4) -> List[int]:
#     q = model.encode([query], normalize_embeddings=True, convert_to_numpy=True).astype("float32")
#     D, I = index.search(q, k)
#     return I[0].tolist()

# def format_sources(indices: List[int], metas: List[dict]) -> str:
#     items = []
#     for i in indices:
#         if i is None or i < 0 or i >= len(metas): 
#             continue
#         items.append(f"Slide {metas[i]['index']} ({metas[i]['image']})")
#     return "Sources: " + ", ".join(items) if items else "Sources: -"

# # def gen_answer(query: str, docs: List[str], indices: List[int]) -> str:
# #     context_blocks = []
# #     for i in indices:
# #         if i is None or i < 0 or i >= len(docs):
# #             continue
# #         context_blocks.append(f"[Slide {i+1}] {docs[i]}")
# #     context = "\n\n".join(context_blocks) if context_blocks else "(no context)"
# #     if USE_OPENAI and oai_client:
# #         sys_prompt = (
# #             "You are a helpful assistant answering questions strictly using the provided slide excerpts. "
# #             "Cite slide numbers inline like [Slide 3] when you use them. If the answer is not present, say so."
# #         )
# #         messages = [
# #             {"role":"system", "content": sys_prompt},
# #             {"role":"user", "content": f"Question: {query}\n\nContext:\n{context}"}
# #         ]
# #         try:
# #             resp = oai_client.chat.completions.create(model=OAI_MODEL, messages=messages)
# #             return resp.choices[0].message.content.strip()
# #         except Exception as e:
# #             print("OpenAI error:", e)

# #     # Extractive fallback
# #     bullet_points = "\n".join([f"- {b}" for b in context_blocks]) if context_blocks else "- No relevant text found."
# #     return f"I couldn't use a generative model, so here are the most relevant snippets:\n\n{bullet_points}"

# def chat_fn(message, history, docs, metas, index, model):
#     top_idx = retrieve(message, index, model, k=4)
#     answer = gen_answer(message, docs, top_idx)
#     answer += "\n\n" + format_sources(top_idx, metas)
#     return answer

# def main():
#     parser = argparse.ArgumentParser()
#     parser.add_argument("slides_json", nargs="?", default="deck/slides.json",
#                         help="Path to slides.json produced by build_slides.py")
#     parser.add_argument("--server-port", type=int, default=7860)
#     args = parser.parse_args()

#     docs, metas, _ = load_slides(args.slides_json)
#     index, emb, model = build_index(docs)

#     demo = gr.ChatInterface(
#         fn=lambda message, history: chat_fn(message, history, docs, metas, index, model),
#         title="Slides RAG Chat",
#         description="Ask questions about your slide deck.",
#     )
#     demo.launch(server_port=args.server_port)

# if __name__ == "__main__":
#     main()

import os, json, argparse
from typing import List
import gradio as gr
import requests
import numpy as np

from sentence_transformers import SentenceTransformer
import faiss

# Gemini API configuration
import google.generativeai as genai
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable not set!")

genai.configure(api_key=GEMINI_API_KEY)
GEMINI_MODEL = "gemini-1.5-flash"  # or "gemini-1.5-pro"

def load_slides(slides_json_path: str):
    with open(slides_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    slides = data.get("slides", [])
    docs = []
    metas = []
    for s in slides:
        text = (s.get("text") or "").strip()
        if not text:
            text = f"(No caption extracted for slide {s.get('index', '?')}. Describe the visual.)"
        docs.append(text)
        metas.append({"index": s.get("index"), "image": s.get("src")})
    return docs, metas, data

def build_index(docs: List[str]):
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    emb = model.encode(docs, normalize_embeddings=True, convert_to_numpy=True).astype("float32")
    dim = emb.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(emb)
    return index, emb, model

# def retrieve(query: str, index, model, k=4) -> List[int]:
#     q = model.encode([query], normalize_embeddings=True, convert_to_numpy=True).astype("float32")
#     D, I = index.search(q, k)
#     return I.tolist()
def retrieve(query: str, index, model, k=4) -> List[int]:
    q = model.encode([query], normalize_embeddings=True, convert_to_numpy=True).astype("float32")
    D, I = index.search(q, k)
    # flatten I if needed
    # If I[0][<something>] is a numpy int, convert to int
    indices = [int(idx) for idx in I[0]]
    return indices


def format_sources(indices: List[int], metas: List[dict]) -> str:
    items = []
    for i in indices:
        if i is None or i < 0 or i >= len(metas):
            continue
        items.append(f"Slide {metas[i]['index']} ({metas[i]['image']})")
    return "Sources: " + ", ".join(items) if items else "Sources: -"

# def gen_answer(query: str, docs: List[str], indices: List[int]) -> str:
#     context_blocks = []
#     # for i in indices:
#     #     if i is None or i < 0 or i >= len(docs):
#     #         continue
#     #     context_blocks.append(f"[Slide {i+1}] {docs[i]}")
#     for i in indices:
#         if not isinstance(i, int):
#             try:
#                 i = int(i)
#             except Exception:
#                 continue
#         if i is None or i < 0 or i >= len(docs):
#             continue
#     # ... rest unchanged ...

#     context = "\n\n".join(context_blocks) if context_blocks else "(no context)"
#     sys_prompt = (
#         "You are a helpful assistant answering questions strictly using the provided slide excerpts. "
#         "Cite slide numbers inline like [Slide 3] when you use them. If the answer is not present, say so."
#     )
#     try:
#         response = genai.generate_content(
#             model=GEMINI_MODEL,
#             contents=f"System: {sys_prompt}\n\nQuestion: {query}\n\nContext:\n{context}"
#         )
#         return response.text.strip()
#     except Exception as e:
#         print("Gemini API error:", e)
#     bullet_points = "\n".join([f"- {b}" for b in context_blocks]) if context_blocks else "- No relevant text found."
#     return f"I couldn't use the Gemini model, so here are the most relevant snippets:\n\n{bullet_points}"

# def gen_answer(query, docs, indices):
#     import google.generativeai as genai
#     context_blocks = []
#     for i in indices:
#         if i is None or i < 0 or i >= len(docs):
#             continue
#         context_blocks.append(f"[Slide {i+1}] {docs[i]}")
#     context = "\n\n".join(context_blocks) if context_blocks else "(no context)"
#     sys_prompt = (
#         "You are a helpful assistant answering questions strictly using the provided slide excerpts. "
#         "Cite slide numbers inline like [Slide 3] when you use them. If the answer is not present, say so."
#     )
#     try:
#         model = genai.GenerativeModel("gemini-1.5-flash")
#         response = model.generate_content(
#             [
#                 {"role": "system", "parts": [sys_prompt]},
#                 {"role": "user", "parts": [f"Question: {query}\n\nContext:\n{context}"]}
#             ]
#         )
#         return response.text.strip()
#     except Exception as e:
#         print("Gemini API error:", e)
#         bullet_points = "\n".join([f"- {b}" for b in context_blocks]) if context_blocks else "- No relevant text found."
#         return f"I couldn't use the Gemini model, so here are the most relevant snippets:\n\n{bullet_points}"

def gen_answer(query, docs, indices):
    import google.generativeai as genai
    context_blocks = []
    for i in indices:
        if i is None or i < 0 or i >= len(docs):
            continue
        context_blocks.append(f"[Slide {i+1}] {docs[i]}")
    context = "\n\n".join(context_blocks) if context_blocks else "(no context)"
    sys_prompt = (
        "You are a helpful assistant answering questions strictly using the provided slide excerpts. "
        "Cite slide numbers inline like [Slide 3] when you use them. If the answer is not present, say so."
    )
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        # Only send user message
        user_content = f"{sys_prompt}\n\nQuestion: {query}\n\nContext:\n{context}"
        response = model.generate_content(user_content)
        return response.text.strip()
    except Exception as e:
        print("Gemini API error:", e)
        bullet_points = "\n".join([f"- {b}" for b in context_blocks]) if context_blocks else "- No relevant text found."
        return f"I couldn't use the Gemini model, so here are the most relevant snippets:\n\n{bullet_points}"


def chat_fn(message, history, docs, metas, index, model):
    top_idx = retrieve(message, index, model, k=4)
    answer = gen_answer(message, docs, top_idx)
    answer += "\n\n" + format_sources(top_idx, metas)
    return answer

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("slides_json", nargs="?", default="deck/slides.json",
                        help="Path to slides.json produced by build_slides.py")
    parser.add_argument("--server-port", type=int, default=7860)
    args = parser.parse_args()

    docs, metas, _ = load_slides(args.slides_json)
    index, emb, model = build_index(docs)

    demo = gr.ChatInterface(
        fn=lambda message, history: chat_fn(message, history, docs, metas, index, model),
        title="Slides RAG Chat",
        description="Ask questions about your slide deck. Uses Google Gemini for answers.",
    )
    demo.launch(server_port=args.server_port)

if __name__ == "__main__":
    main()

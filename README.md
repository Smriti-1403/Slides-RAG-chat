
# Webpage → Slides + RAG Chat (Demo)

This repo contains:
- `build_slides.py`: turns any webpage URL into a **Reveal.js** slide deck and writes `deck/slides.json` (per-slide text + image paths).
- `rag_chat.py`: a lightweight **RAG chat** over the generated slides using SentenceTransformers + FAISS. Optionally uses Google Gemini for fluent answers.

## Setup
```powershell
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

## 1) Build slides from a URL
```powershell
python build_slides.py "https://example.com"
# Outputs: deck/index.html, deck/slides.json, deck/slides/*.png
# Open deck/index.html in your browser
```

## 2) Start RAG chat over the slides
```powershell
# Optional (improves answers):
$env:GEMINI_API_KEY="your_actual_key"
       

python rag_chat.py deck/slides.json
# Visit http://127.0.0.1:7860
```

### How it works
- **Segmentation**: Uses semantic blocks/headings (main/section/article/h1–h3); falls back to fixed slices.
- **Rendering**: One **full-page screenshot** via Playwright → cropped into slide images with PIL. Guarantees visual fidelity.
- **RAG**: Per-slide text snippets are embedded with `all-MiniLM-L6-v2`. FAISS does top-k search; top hits are sent to the LLM (if available).

### Notes
- If a slide lacks extracted text, the chat still references it (you'll see "(No caption extracted...)" ), but answers will be better when the page has clear headings/paragraphs.
- You can replace embeddings/model easily; the indexer is ~20 lines in `rag_chat.py`.

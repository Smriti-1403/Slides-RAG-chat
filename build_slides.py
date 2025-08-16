
import os, pathlib, re, json
from bs4 import BeautifulSoup
from jinja2 import Template
from PIL import Image
from playwright.sync_api import sync_playwright

REVEAL_CSS = "https://unpkg.com/reveal.js/dist/reveal.css"
REVEAL_THEME = "https://unpkg.com/reveal.js/dist/theme/black.css"
REVEAL_JS = "https://unpkg.com/reveal.js/dist/reveal.js"

HTML_TEMPLATE = Template(r"""
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>{{ title }}</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="stylesheet" href="{{ reveal_css }}">
  <link rel="stylesheet" href="{{ reveal_theme }}" id="theme">
  <style>
    .slide-img { max-width: 100%; height: auto; display:block; margin:0 auto; }
    .caption { font-size: 0.7em; opacity: .75; margin-top:.5rem; }
    body { background: #111;}
  </style>
</head>
<body>
<div class="reveal">
  <div class="slides">
    {% for slide in slides %}
    <section>
      <img class="slide-img" src="{{ slide['src'] }}" alt="{{ slide['alt'] }}">
      {% if slide['text'] %}
      <p class="caption">{{ slide['text'] }}</p>
      {% endif %}
    </section>
    {% endfor %}
  </div>
</div>
<script src="{{ reveal_js }}"></script>
<script>Reveal.initialize({ hash:true });</script>
</body>
</html>
""")

def _js_collect_segments():
    return r"""
() => {
  // Prefer semantic blocks & headings
  const candidates = Array.from(document.querySelectorAll(
    'main, article, section, div[id*="section" i], div[class*="section" i], h1, h2, h3'
  ));
  const uniq = [];
  let lastTop = -1;

  function cleanText(t) {
    return (t || "").replace(/\s+/g, " ").trim();
  }

  for (const el of candidates) {
    const r = el.getBoundingClientRect();
    if (r.width < 300 || r.height < 80) continue;
    const top = Math.round(r.top + window.scrollY);
    if (Math.abs(top - lastTop) > 40) {
      const snippet = cleanText(el.innerText || el.textContent || "");
      uniq.push({ top, height: Math.round(r.height), text: snippet.slice(0, 280) });
      lastTop = top;
    }
  }

  // Fallback slicing if too few segments
  const docH = document.documentElement.scrollHeight;
  if (uniq.length < 2) {
    const maxH = 1000;
    let y = 0;
    const width = document.documentElement.clientWidth;
    const out = [];
    while (y < docH) {
      out.push({ top: y, height: Math.min(maxH, docH - y), text: "" });
      y += maxH;
    }
    return { segments: out, width: width, height: docH };
  }

  const width = document.documentElement.clientWidth;
  return { segments: uniq, width: width, height: docH };
}
"""


def extract_captions(html):
    soup = BeautifulSoup(html, "html.parser")
    texts = []
    for el in soup.select("h1, h2, h3, p, li"):
        import re as _re
        t = _re.sub(r"\s+", " ", el.get_text(" ", strip=True))
        if 40 <= len(t) <= 240:
            texts.append(t)
    return texts


def build(url, outdir="deck", width=1200, device_scale_factor=1):
    out = pathlib.Path(outdir)
    (out / "slides").mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": width, "height": 900},
            device_scale_factor=device_scale_factor
        )
        page = ctx.new_page()
        page.goto(url, wait_until="networkidle", timeout=90000)
        page.evaluate("window.scrollTo(0,0)")

        # Collect segments & basic snippets
        data = page.evaluate(_js_collect_segments())
        segments = data["segments"]
        page_width = data["width"]
        page_height = data["height"]

        html = page.content()
        captions = extract_captions(html)

        # One full-page screenshot -> crop with PIL for precise regions
        full_path = out / "full_page.png"
        page.screenshot(path=str(full_path), full_page=True)
        from PIL import Image
        img = Image.open(full_path)
        img_w, img_h = img.size  # pixels

        # device_scale_factor==1 ensures CSS px == image px; otherwise scale
        scale_w = img_w / page_width if page_width else 1.0

        slides_meta = []
        for i, seg in enumerate(segments, start=1):
            y = max(0, int(seg["top"] * scale_w))
            h = int(seg["height"] * scale_w)
            box = (0, y, img_w, min(img_h, y + h))
            crop = img.crop(box)
            fn = f"slides/slide_{i:03d}.png"
            crop.save(out / fn)

            slide_text = seg.get("text") or (captions[i-1] if i-1 < len(captions) else "")
            slides_meta.append({
                "index": i,
                "src": fn,
                "alt": f"Slide {i}",
                "text": slide_text.strip()
            })

        html_out = HTML_TEMPLATE.render(
            title=f"Slides from {url}",
            reveal_css=REVEAL_CSS, reveal_theme=REVEAL_THEME, reveal_js=REVEAL_JS,
            slides=slides_meta
        )
        (out / "index.html").write_text(html_out, encoding="utf-8")

        # Write machine-readable metadata for RAG
        meta = {
            "title": f"Slides from {url}",
            "source_url": url,
            "page_width_css_px": page_width,
            "page_height_css_px": page_height,
            "slides": slides_meta
        }
        (out / "slides.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

        browser.close()

    return str(out.resolve())


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
    print("Building deck for:", url)
    path = build(url)
    print("Wrote deck to:", path)

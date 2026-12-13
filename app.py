import asyncio
import base64
import hashlib
import html as html_lib
import io
import json
import os
import threading
import time
import urllib.parse

from PIL import Image, ImageChops, ImageFilter
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types

try:
    import qrcode
except ImportError:
    qrcode = None

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    from rembg import remove as rembg_remove
except ImportError:
    rembg_remove = None

st.set_page_config(page_title="BUNAKAR — From Loom to Listing in 30 Seconds", layout="wide")

CACHE_DIR = "voice_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

GUIDED_STEPS = [
    {
        "key": "weaver_shop_name",
        "title": "Step 1 of 8 • Weaver / Shop Name",
        "prompts": {
            "or-IN": "ପାଠ ୧. ଆପଣଙ୍କର ବୁଣାକାର ନାମ ବା ଦୋକାନର ନାମ କ'ଣ? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 1. உங்கள் நெசவாளர் பெயர் அல்லது கடையின் பெயர் என்ன? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 1. What is your weaver name or shop name? Record your answer.",
            "hi-IN": "Step 1. Aapka weaver naam ya shop ka naam kya hai? Record karke jawab dein.",
        },
        "question": "What is your weaver name or shop name?",
        "placeholder": "உதா: விக்னேஷ் சம்பல்பூரி நெசவு / ଉଦା: ଲକ୍ଷ୍ମୀ ଭୋଇ • ବରପାଲି",
        "type": "text",
    },
    {
        "key": "product_name",
        "title": "Step 2 of 8 • Product Name",
        "prompts": {
            "or-IN": "ପାଠ ୨. ଆପଣଙ୍କର ଶାଢ଼ୀ ବା ହସ୍ତତନ୍ତ ଜିନିଷର ନାମ କ'ଣ? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 2. உங்கள் சேலை அல்லது கைத்தறி பொருளின் பெயர் என்ன? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 2. What is the name of your saree or handloom product? Record your answer.",
            "hi-IN": "Step 2. Aapki saree ya handloom product ka naam kya hai? Record karke jawab dein.",
        },
        "question": "What is the name of your saree or handloom product?",
        "placeholder": "உதா: பட்டு சேலை / ଉଦା: ସମ୍ବଲପୁରୀ ବାନ୍ଧ ଶାଢ଼ୀ",
        "type": "text",
    },
    {
        "key": "village_name",
        "title": "Step 3 of 8 • Village",
        "prompts": {
            "or-IN": "ପାଠ ୩. ଆପଣ କେଉଁ ଗାଁରେ ବୁଣାକାର କାମ କରନ୍ତି? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 3. நீங்கள் எந்த ஊரில் நெசவு செய்கிறீர்கள்? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 3. Which village are you weaving in? Record your answer.",
            "hi-IN": "Step 3. Aap kis gaon mein bunai karte hain? Record karke jawab dein.",
        },
        "question": "Which village is this handloom piece from?",
        "placeholder": "உதா: தாரமங்கலம் / ଉଦା: ବରପାଲି",
        "type": "text",
    },
    {
        "key": "district_name",
        "title": "Step 4 of 8 • District",
        "prompts": {
            "or-IN": "ପାଠ ୪. ଆପଣଙ୍କର ଜିଲ୍ଲା କ'ଣ? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 4. உங்கள் மாவட்டம் எது? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 4. Which district is your weaving location in? Record your answer.",
            "hi-IN": "Step 4. Aapka jila kaunsa hai? Record karke jawab dein.",
        },
        "question": "Which district is your weaving location in?",
        "placeholder": "உதா: சேலம் / ଉଦା: ବରଗଡ଼",
        "type": "text",
    },
    {
        "key": "fabric_type",
        "title": "Step 5 of 8 • Fabric Type",
        "prompts": {
            "or-IN": "ପାଠ ୫. ଏହା କେଉଁ କପଡ଼ା ବା ସୂତାରେ ବୁଣାଯାଇଛି? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 5. இது எந்த துணி அல்லது நூலால் நெய்யப்பட்டது? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 5. What type of fabric or yarn is used? Record your answer.",
            "hi-IN": "Step 5. Isme kaunsa kapda ya dhaga istemal hua hai? Record karke jawab dein.",
        },
        "question": "What type of fabric or yarn is used?",
        "placeholder": "உதா: தூய பருத்தி / ଉଦା: ଖାଣ୍ଟି ହାତବୁଣା ସୂତା",
        "type": "text",
    },
    {
        "key": "main_colour",
        "title": "Step 6 of 8 • Main Colour",
        "prompts": {
            "or-IN": "ପାଠ ୬. ଏହି ଶାଢ଼ୀର ମୁଖ୍ୟ ରଙ୍ଗ କ'ଣ? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 6. இந்த சேலையின் முக்கிய நிறம் என்ன? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 6. What are the main colours of this saree? Record your answer.",
            "hi-IN": "Step 6. Is saree ke mukhya rang kaunse hain? Record karke jawab dein.",
        },
        "question": "What are the main colours of this saree?",
        "placeholder": "உதா: நீலம் மற்றும் தங்கம் / ଉଦା: ନୀଳ ଓ ସବୁଜ ବାନ୍ଧ",
        "type": "text",
    },
    {
        "key": "price_inr",
        "title": "Step 7 of 8 • Expected Selling Price (INR ₹)",
        "prompts": {
            "or-IN": "ପାଠ ୭. ଆପଣ ଏହାର କେତେ ଦାମ୍ ଆଶା କରୁଛନ୍ତି? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 7. இந்த பொருளுக்கு நீங்கள் எதிர்பார்க்கும் விலை எவ்வளவு? பதிவு செய்து பதில் சொல்லுங்கள்.",
            "en-IN": "Step 7. What selling price in rupees do you expect for this piece? Record your answer.",
            "hi-IN": "Step 7. Aap iski kitni keemat chahte hain? Record karke jawab dein.",
        },
        "question": "What selling price (in ₹) do you expect for this piece?",
        "placeholder": "9500",
        "type": "number",
    },
    {
        "key": "weaving_notes",
        "title": "Step 8 of 8 • Craft & Weaving Story",
        "prompts": {
            "or-IN": "ପାଠ ୮. ବୁଣିବା ସମୟ ବା ଅନ୍ୟ କୌଣସି ବିଶେଷ କଥା କହିବାକୁ ଚାହାଁନ୍ତି କି? ରେକର୍ଡ କରି ଉତ୍ତର ଦିଅନ୍ତୁ।",
            "ta-IN": "படி 8. நெய்ய ஆகும் நாட்கள் அல்லது சிறப்பு விவரங்கள் ஏதேனும் சொல்ல விரும்புகிறீர்களா? பதிவு செய்யுங்கள்.",
            "en-IN": "Step 8. Any weaving time, motifs, or extra details to share? Record your answer.",
            "hi-IN": "Step 8. Bunai ka samay ya koi aur jaankari deni hai? Record karke jawab dein.",
        },
        "question": "Any special motifs, weaving time, or details you want buyers to know?",
        "placeholder": "உதா: 10 நாட்களில் நெய்யப்பட்டது / ଉଦା: ୩୦ ଦିନରେ ବାନ୍ଧ କଳାରେ ବୁଣା",
        "type": "textarea",
    },
]

LABEL_TEXT = "Your answer"
LABEL_NUMBER = "Enter amount in INR (₹)"
LANG_NAMES = {"or-IN": "Odia", "ta-IN": "Tamil", "en-IN": "English", "hi-IN": "Hindi"}
STOREFRONT_LANGS = [
    ("ଓଡ଼ିଆ", "or-IN"),
    ("தமிழ்", "ta-IN"),
    ("English", "en-IN"),
    ("हिंदी", "hi-IN"),
]

# --- SESSION STATE ---
if "guided_step" not in st.session_state:
    st.session_state.guided_step = 0
if "guided_answers" not in st.session_state:
    st.session_state.guided_answers = {step["key"]: None for step in GUIDED_STEPS}
if "guided_completed" not in st.session_state:
    st.session_state.guided_completed = False
if "speak_nonce" not in st.session_state:
    st.session_state.speak_nonce = 0
if "hide_question_text" not in st.session_state:
    st.session_state.hide_question_text = True
if "voice_lang" not in st.session_state:
    st.session_state.voice_lang = "or-IN"
if "last_spoken_key" not in st.session_state:
    st.session_state.last_spoken_key = None
if "storefront_bundle" not in st.session_state:
    st.session_state.storefront_bundle = None
if "storefront_lang" not in st.session_state:
    st.session_state.storefront_lang = "or-IN"
if "show_ai_ledger" not in st.session_state:
    st.session_state.show_ai_ledger = False
if "listings_count" not in st.session_state:
    st.session_state.listings_count = 0
if "total_ai_calls" not in st.session_state:
    st.session_state.total_ai_calls = 0


def sanitize_api_key(raw_key: str) -> str:
    """Strips whitespace and non-ASCII characters that break HTTP headers."""
    if not raw_key:
        return ""
    return "".join(ch for ch in raw_key.strip() if 32 <= ord(ch) < 127).strip()


def build_short_buyer_caption(det: dict, lang_pack: dict, cleaned_upi: str = "", suggested_range: str = "") -> str:
    """Builds a concise share message to send along with the buyer HTML page."""
    headline_txt = lang_pack.get("headline") or det.get("product_name_val") or "Handloom Creation"
    price_txt = det.get("price_display") or "Price on inquiry"
    origin_txt = det.get("shop_display") or ""
    if det.get("village_val") and det.get("village_val") != "Not provided":
        origin_txt = f"{origin_txt} • {det['village_val']}".strip(" •")

    parts = [f"{headline_txt} — {price_txt}"]
    if suggested_range:
        parts.append(f"Fair Price Guide: {suggested_range}")
    if origin_txt and origin_txt != "Not provided":
        parts.append(f"Weaver: {origin_txt}")
    if cleaned_upi:
        parts.append(f"Direct UPI: {cleaned_upi}")
    parts.append("Open the attached BUNAKAR buyer HTML page to read in 4 languages and scan/pay via UPI.")
    return "\n".join(parts)


def build_buyer_html(
    det: dict,
    translations: dict,
    initial_lang: str,
    cutout_bytes: bytes | None,
    cleaned_upi: str,
    upi_uri: str,
    qr_bytes: bytes | None,
    suggested_range: str = "",
    suggested_reason: str = "",
) -> str:
    """Generates a standalone interactive HTML storefront page for buyers."""
    img_tag = ""
    if cutout_bytes:
        b64_img = base64.b64encode(cutout_bytes).decode("utf-8")
        img_tag = f'<img src="data:image/png;base64,{b64_img}" alt="Handloom Saree" class="saree-img" />'

    qr_html = ""
    if qr_bytes:
        b64_qr = base64.b64encode(qr_bytes).decode("utf-8")
        qr_html = (
            f'<div class="qr-box">'
            f'<img src="data:image/png;base64,{b64_qr}" alt="UPI QR Code" width="176" />'
            f'<div class="qr-cap">Scan with GPay / PhonePe / Paytm / BHIM</div>'
            f"</div>"
        )

    pay_controls_html = ""
    if cleaned_upi:
        safe_uri = html_lib.escape(upi_uri or "", quote=True)
        safe_upi = html_lib.escape(cleaned_upi, quote=True)
        pay_controls_html = (
            f'<div class="btn-row">'
            f'<a href="{safe_uri}" class="btn-pay">Open UPI App on Mobile ({html_lib.escape(det["price_display"])})</a>'
            f'<button type="button" class="btn-copy" onclick="copyUpiId(\'{safe_upi}\')">Copy UPI ID</button>'
            f"</div>"
            f'<div id="copyStatus" class="upi-meta"></div>'
            f'<div class="upi-hint">On a mobile phone, "Open UPI App on Mobile" launches your UPI app. On a laptop/desktop, scan the QR code with your phone or copy the UPI ID.</div>'
        )

    safe_json_data = json.dumps(
        {
            "translations": translations or {},
            "fallback": {
                "headline": det.get("product_name_val", "Handloom Creation"),
                "price": det.get("price_display", "Not provided"),
                "suggestedRange": suggested_range,
                "suggestedReason": suggested_reason,
                "origin": f"{det.get('shop_display', '')} • {det.get('village_val', '')}, {det.get('district_val', '')}".strip(" •,"),
                "fabric": det.get("fabric_val", "Not provided"),
                "colour": det.get("colour_val", "Not provided"),
                "notes": det.get("notes_val", "Not provided"),
                "upiId": cleaned_upi,
            },
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    safe_initial_lang = json.dumps(initial_lang)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{html_lib.escape(det.get("product_name_val", "BUNAKAR Handloom Listing"))}</title>
<style>
  body {{
    margin: 0; padding: 20px;
    background: #050811; color: #FFFFFF;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }}
  .wrap {{ max-width: 920px; margin: 0 auto; }}
  .lang-bar {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }}
  .lang-btn {{
    background: #0F172A; color: #FFFFFF; border: 1px solid #3B82F6;
    padding: 8px 14px; border-radius: 8px; font-weight: 700; cursor: pointer;
  }}
  .lang-btn.active {{ background: #D4FF24; color: #050811; border-color: #D4FF24; }}
  .card {{
    background: #0B1221; border: 1.5px solid #3B82F6; border-top: 4px solid #D4FF24;
    border-radius: 16px; padding: 24px; display: grid; grid-template-columns: 1fr 1.4fr; gap: 24px;
  }}
  @media (max-width: 720px) {{ .card {{ grid-template-columns: 1fr; }} }}
  .saree-img {{ width: 100%; border-radius: 12px; background: #11192C; padding: 8px; box-sizing: border-box; }}
  .badge {{ color: #D4FF24; font-weight: 800; font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; }}
  h1 {{ margin: 6px 0 8px 0; font-size: 26px; line-height: 1.2; }}
  .price {{ color: #D4FF24; font-size: 22px; font-weight: 800; margin-bottom: 8px; }}
  .price-guide {{ background: #060A14; border-left: 3px solid #3B82F6; padding: 10px 12px; border-radius: 8px; margin-bottom: 14px; font-size: 13px; color: #E2E8F0; }}
  .story {{ line-height: 1.65; color: #F1F5F9; margin-bottom: 16px; }}
  .row {{ background: #060A14; border-left: 3px solid #D4FF24; padding: 10px 12px; border-radius: 8px; margin-bottom: 10px; font-size: 14px; }}
  .actions {{ margin-top: 18px; display: flex; flex-direction: column; gap: 10px; }}
  .btn-row {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
  .btn-pay {{
    display: inline-block; text-align: center; text-decoration: none;
    background: #D4FF24; color: #050811; font-weight: 800;
    padding: 11px 18px; border-radius: 10px;
  }}
  .btn-copy {{
    background: #0F172A; color: #FFFFFF; border: 1px solid #3B82F6;
    font-weight: 700; padding: 11px 16px; border-radius: 10px; cursor: pointer;
  }}
  .upi-meta {{ font-size: 13px; color: #D4FF24; min-height: 18px; }}
  .upi-hint {{ font-size: 12px; color: #CBD5E1; line-height: 1.5; }}
  .qr-box {{ text-align: center; margin-top: 12px; }}
  .qr-box img {{ border-radius: 10px; background: #FFFFFF; padding: 6px; }}
  .qr-cap {{ font-size: 12px; color: #CBD5E1; margin-top: 6px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="lang-bar">
    <button class="lang-btn" data-lang="or-IN" onclick="setLang('or-IN')">ଓଡ଼ିଆ</button>
    <button class="lang-btn" data-lang="ta-IN" onclick="setLang('ta-IN')">தமிழ்</button>
    <button class="lang-btn" data-lang="en-IN" onclick="setLang('en-IN')">English</button>
    <button class="lang-btn" data-lang="hi-IN" onclick="setLang('hi-IN')">हिंदी</button>
  </div>
  <div class="card">
    <div>
      {img_tag}
      {qr_html}
    </div>
    <div>
      <div id="badge" class="badge"></div>
      <h1 id="headline"></h1>
      <div id="price" class="price"></div>
      <div id="priceGuide" class="price-guide" style="display:none;"></div>
      <p id="story" class="story"></p>
      <div id="origin" class="row"></div>
      <div id="fabric" class="row"></div>
      <div id="colour" class="row"></div>
      <div id="notes" class="row"></div>
      <p id="buyerNote" class="story" style="font-style:italic;"></p>
      <div class="actions">
        {pay_controls_html}
        <div id="upiMeta" class="upi-meta"></div>
      </div>
    </div>
  </div>
</div>
<script>
const BUNDLE = {safe_json_data};
function setLang(code) {{
  document.querySelectorAll('.lang-btn').forEach(b => b.classList.toggle('active', b.dataset.lang === code));
  const pack = (BUNDLE.translations && (BUNDLE.translations[code] || BUNDLE.translations['en-IN'])) || {{}};
  const fb = BUNDLE.fallback || {{}};
  document.getElementById('badge').textContent = pack.badge || 'BUNAKAR DIRECT HANDLOOM';
  document.getElementById('headline').textContent = pack.headline || fb.headline || '';
  document.getElementById('price').textContent = fb.price || '';
  const pgEl = document.getElementById('priceGuide');
  if (fb.suggestedRange) {{
    pgEl.style.display = 'block';
    pgEl.innerHTML = '<strong>Suggested Fair Price Range:</strong> ' + fb.suggestedRange + (fb.suggestedReason ? ('<br><span style="color:#CBD5E1;">' + fb.suggestedReason + '</span>') : '');
  }} else {{
    pgEl.style.display = 'none';
  }}
  document.getElementById('story').textContent = pack.heritage_story || '';
  document.getElementById('origin').textContent = 'Origin: ' + (pack.origin_line || fb.origin || '');
  document.getElementById('fabric').textContent = 'Fabric & Weave: ' + (pack.fabric_line || fb.fabric || '');
  document.getElementById('colour').textContent = 'Color & Motifs: ' + (pack.color_line || fb.colour || '');
  document.getElementById('notes').textContent = 'Craft & Care: ' + (pack.notes_line || fb.notes || '');
  document.getElementById('buyerNote').textContent = pack.buyer_note || '';
  document.getElementById('upiMeta').textContent = fb.upiId ? ('Direct Weaver UPI ID: ' + fb.upiId) : '';
}}
function copyUpiId(upi) {{
  const statusEl = document.getElementById('copyStatus');
  if (!upi) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(upi).then(() => {{
      if (statusEl) statusEl.textContent = 'Copied UPI ID: ' + upi;
    }}).catch(() => {{
      if (statusEl) statusEl.textContent = 'UPI ID: ' + upi;
    }});
  }} else if (statusEl) {{
    statusEl.textContent = 'UPI ID: ' + upi;
  }}
}}
setLang({safe_initial_lang});
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# TEXT TO SPEECH
# ---------------------------------------------------------------------------
EDGE_VOICES = {
    "or-IN": ["or-IN-SukantNeural", "or-IN-SubhasiniNeural"],
    "ta-IN": ["ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"],
    "hi-IN": ["hi-IN-SwaraNeural", "hi-IN-MadhurNeural"],
    "en-IN": ["en-IN-NeerjaNeural", "en-IN-PrabhatNeural"],
}
GTTS_LANGS = {"or-IN": "or", "ta-IN": "ta", "en-IN": "en", "hi-IN": "hi"}
MIME_BY_EXT = {"mp3": "audio/mp3", "wav": "audio/wav", "m4a": "audio/mp4", "ogg": "audio/ogg"}


async def _edge_tts_bytes(text: str, voice: str) -> bytes:
    communicate = edge_tts.Communicate(text, voice)
    chunks = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def _run_async(coro_factory):
    box = {}

    def runner():
        try:
            box["v"] = asyncio.run(coro_factory())
        except Exception as e:
            box["e"] = e

    t = threading.Thread(target=runner, daemon=True)
    t.start()
    t.join(timeout=20)
    if "e" in box:
        raise box["e"]
    if "v" not in box:
        raise TimeoutError("TTS synthesis timed out")
    return box["v"]


def _cache_stem(lang: str, step_idx: int, text: str) -> str:
    digest = hashlib.sha256(f"{lang}:{text}".encode("utf-8")).hexdigest()[:10]
    return f"{lang}_step{step_idx + 1}_{digest}"


def _find_saved_audio(stem: str):
    for ext, mime in MIME_BY_EXT.items():
        path = os.path.join(CACHE_DIR, f"{stem}.{ext}")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            with open(path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8"), "cached audio", mime
    return None


def _save_audio(stem: str, data: bytes, ext: str):
    try:
        path = os.path.join(CACHE_DIR, f"{stem}.{ext}")
        with open(path, "wb") as f:
            f.write(data)
    except Exception:
        pass


def make_audio_b64(text: str, lang: str, key: str, step_idx: int, tts_model: str):
    stem = _cache_stem(lang, step_idx, text)
    saved = _find_saved_audio(stem)
    if saved:
        b64, engine, mime = saved
        return b64, engine, mime, ""

    errors = []

    if edge_tts is not None:
        for voice in EDGE_VOICES.get(lang, []):
            try:
                data = _run_async(lambda v=voice: _edge_tts_bytes(text, v))
                if data:
                    _save_audio(stem, data, "mp3")
                    return base64.b64encode(data).decode("utf-8"), f"edge-tts ({voice})", "audio/mp3", ""
            except Exception as e:
                errors.append(f"edge-tts ({voice}): {str(e)[:80]}")
                break

    gtts_code = GTTS_LANGS.get(lang)
    if gTTS is not None and gtts_code:
        try:
            fp = io.BytesIO()
            gTTS(text=text, lang=gtts_code, slow=False).write_to_fp(fp)
            fp.seek(0)
            data = fp.read()
            if data:
                _save_audio(stem, data, "mp3")
                return base64.b64encode(data).decode("utf-8"), "gTTS", "audio/mp3", ""
        except Exception as e:
            errors.append(f"gTTS: {str(e)[:80]}")

    return None, None, None, " | ".join(errors)


def speak_aloud(text: str, nonce: int, lang: str, play: bool, key: str, step_idx: int, tts_model: str) -> str:
    if not play:
        components.html("<div></div>", height=0)
        return ""

    b64, engine, mime, err_msg = make_audio_b64(text, lang, key, step_idx, tts_model)
    if b64:
        components.html(
            f"""
            <div style="color:#D4FF24; font-size:0.85rem; margin-bottom:4px; font-family:sans-serif;">
                🔊 Playing audio in {lang} ({engine})
            </div>
            <audio id="bunakar-audio-{nonce}" autoplay controls style="width:100%; height:32px;">
                <source src="data:{mime};base64,{b64}" type="{mime}">
            </audio>
            <script>
                (function() {{
                    const a = document.getElementById("bunakar-audio-{nonce}");
                    if (a) {{ a.volume = 1.0; a.play().catch(function() {{}}); }}
                }})();
            </script>
            """,
            height=62,
        )
        return ""

    payload = json.dumps(text, ensure_ascii=False)
    lang_json = json.dumps(lang)
    components.html(
        f"""
        <div id="tts-info-{nonce}" style="color:#FFFFFF; font-size:0.85rem; font-family:sans-serif;"></div>
        <script>
        (function() {{
            const msgText = {payload};
            const langCode = {lang_json};
            const infoEl = document.getElementById("tts-info-{nonce}");
            if (!('speechSynthesis' in window)) {{
                infoEl.textContent = "Speech synthesis not supported in this browser.";
                return;
            }}
            function findVoice(code) {{
                const voices = window.speechSynthesis.getVoices() || [];
                const lower = code.toLowerCase();
                const prefix = lower.split("-")[0];
                return voices.find(v => (v.lang || "").toLowerCase() === lower) ||
                       voices.find(v => (v.lang || "").toLowerCase().startsWith(prefix)) || null;
            }}
            function runSpeak() {{
                try {{ window.speechSynthesis.cancel(); }} catch (e) {{}}
                const u = new SpeechSynthesisUtterance(msgText);
                u.lang = langCode; u.rate = 0.9;
                const v = findVoice(langCode);
                if (v) {{ u.voice = v; infoEl.textContent = "Speaking (" + v.name + ")"; }}
                else {{ infoEl.textContent = "No " + langCode + " voice in this browser."; }}
                window.speechSynthesis.speak(u);
            }}
            if (window.speechSynthesis.getVoices().length > 0) runSpeak();
            else {{
                window.speechSynthesis.addEventListener("voiceschanged", runSpeak, {{ once: true }});
                setTimeout(runSpeak, 300);
            }}
        }})();
        </script>
        """,
        height=40,
    )
    return err_msg


# ---------------------------------------------------------------------------
# SPEECH TO TEXT & SAREE BACKGROUND REMOVAL / STOREFRONT HELPERS
# ---------------------------------------------------------------------------
def transcribe_audio(audio_bytes: bytes, mime_type: str, key: str, model: str, lang_name: str, is_number: bool) -> str:
    clean_key = sanitize_api_key(key)
    client = genai.Client(api_key=clean_key)
    if is_number:
        instr = (
            f"Transcribe this {lang_name} speech. It is a price in rupees. "
            "Output ONLY the number in plain digits 0-9, nothing else."
        )
    else:
        instr = (
            f"Transcribe this speech exactly as spoken in {lang_name}. "
            f"Write it in the native {lang_name} script. Output ONLY the transcript, nothing else."
        )
    resp = client.models.generate_content(
        model=model,
        contents=[instr, types.Part.from_bytes(data=audio_bytes, mime_type=mime_type or "audio/wav")],
    )
    st.session_state.total_ai_calls += 1
    return (getattr(resp, "text", "") or "").strip()


def _fallback_edge_cutout(pil_rgba: Image.Image) -> Image.Image:
    """Removes uniform outer background while preserving saree pixels."""
    w, h = pil_rgba.size
    rgb = pil_rgba.convert("RGB")
    border_pixels = []
    for x in range(w):
        border_pixels.append(rgb.getpixel((x, 0)))
        border_pixels.append(rgb.getpixel((x, h - 1)))
    for y in range(h):
        border_pixels.append(rgb.getpixel((0, y)))
        border_pixels.append(rgb.getpixel((w - 1, y)))

    bg_color = max(set(border_pixels), key=border_pixels.count)
    bg_img = Image.new("RGB", (w, h), bg_color)
    diff = ImageChops.difference(rgb, bg_img).convert("L")
    mask = (
        diff.point(lambda p: 255 if p > 28 else 0)
        .filter(ImageFilter.MaxFilter(3))
        .filter(ImageFilter.GaussianBlur(1))
    )
    out = pil_rgba.copy()
    out.putalpha(mask)
    return out


def remove_saree_background(raw_bytes: bytes) -> tuple[bytes, str, bool]:
    """Removes background on the uploaded saree photo and verifies transparency."""
    pil_img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")

    if rembg_remove is not None:
        try:
            cutout_bytes = rembg_remove(raw_bytes)
            if cutout_bytes:
                cut_pil = Image.open(io.BytesIO(cutout_bytes)).convert("RGBA")
                alpha = cut_pil.getchannel("A")
                extrema = alpha.getextrema()
                if extrema and extrema[0] < 250:
                    buf = io.BytesIO()
                    cut_pil.save(buf, format="PNG")
                    return buf.getvalue(), "Background removed cleanly (rembg cutout)", True
        except Exception:
            pass

    fallback_pil = _fallback_edge_cutout(pil_img)
    buf = io.BytesIO()
    fallback_pil.save(buf, format="PNG")
    return buf.getvalue(), "Border background cutout applied", False


def build_multilingual_storefront(
    client: genai.Client,
    text_model: str,
    saree_png_bytes: bytes | None,
    details: dict,
) -> dict:
    """Generates rich storefront details in Odia, Tamil, English, and Hindi plus a suggested fair price range."""
    base_context = (
        f"Weaver / Shop Name: {details['shop_display']}\n"
        f"Product Name: {details['product_name_val']}\n"
        f"Village: {details['village_val']}\n"
        f"District: {details['district_val']}\n"
        f"Fabric Type: {details['fabric_val']}\n"
        f"Main Colour: {details['colour_val']}\n"
        f"Expected Selling Price: {details['price_display']}\n"
        f"Craft & Weaving Story: {details['notes_val']}\n"
    )
    prompt = (
        "You are a master handloom curator and storytelling copywriter for BUNAKAR. "
        "Using ONLY the verified weaver details and the attached saree image (if provided) "
        "without inventing false claims or unverified certifications, write deep, evocative, "
        "editorial-grade storefront copy in ALL FOUR languages: 'or-IN' (Odia), 'ta-IN' (Tamil), "
        "'en-IN' (English), and 'hi-IN' (Hindi). Return ONLY valid JSON with:\n"
        "- 'price_suggestion': an object with:\n"
        "    - 'range': realistic Indian handloom fair price range in INR (e.g., '₹2,500 – ₹3,800' for cotton handloom, '₹6,000 – ₹10,500' for silk or double ikat, adjusting sensibly based on the weaver's stated fabric, weave complexity, and time taken)\n"
        "    - 'reason': 1 short clear sentence explaining why this price band fits the stated fabric, craft, and time\n"
        "- 'or-IN', 'ta-IN', 'en-IN', 'hi-IN': each language object must have:\n"
        "    - 'badge': short origin/loom tag in that language\n"
        "    - 'headline': expressive editorial title naming the handloom piece and weaver/origin\n"
        "    - 'heritage_story': 4-5 rich sentences exploring the regional handloom tradition, artisan dedication, and character of the piece\n"
        "    - 'fabric_line': detailed 2 sentence breakdown of yarn feel, drape, and weave texture visible or stated\n"
        "    - 'color_line': detailed 2 sentence observation of palette, contrast, border bands, pallu, and motifs\n"
        "    - 'notes_line': detailed 2 sentence story of handloom effort, time taken, and care/handling notes\n"
        "    - 'origin_line': 1-2 sentence note on the weaver, village, and handloom heritage\n"
        "    - 'buyer_note': warm, memorable closing paragraph inviting buyers to support the weaver directly\n\n"
        + base_context
    )
    contents = [prompt]
    if saree_png_bytes:
        contents.append(types.Part.from_bytes(data=saree_png_bytes, mime_type="image/png"))

    resp = client.models.generate_content(
        model=text_model,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
        ),
    )
    st.session_state.total_ai_calls += 1
    raw_text = (getattr(resp, "text", "") or "").strip()
    parsed = json.loads(raw_text)
    return parsed if isinstance(parsed, dict) else {}


def show_dark_notice(message: str, kind: str = "error"):
    """Renders high-contrast dark status/error banners without Streamlit white-box overrides."""
    border_col = "#EF4444" if kind == "error" else ("#D4FF24" if kind == "success" else "#3B82F6")
    bg_col = "#1A0B10" if kind == "error" else ("#121E08" if kind == "success" else "#0B1221")
    st.markdown(
        f"""
        <div style="background:{bg_col}; border:1px solid {border_col}; border-left:4px solid {border_col};
                    border-radius:10px; padding:0.85rem 1.1rem; margin:0.6rem 0;
                    color:#FFFFFF; font-size:0.95rem; line-height:1.5;">
            {message}
        </div>
        """,
        unsafe_allow_html=True,
    )


# --- STYLES ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,700;1,600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    .stApp {
        background:
            radial-gradient(circle at 82% 22%, rgba(21, 88, 201, 0.32), transparent 45%),
            radial-gradient(circle at 15% 80%, rgba(21, 88, 201, 0.18), transparent 42%),
            linear-gradient(135deg, #030407 0%, #060A14 55%, #030407 100%);
        color: #FFFFFF;
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    section[data-testid="stSidebar"] {
        background: #030407 !important;
        border-right: 1px solid rgba(21, 88, 201, 0.45);
    }
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #FFFFFF !important;
    }

    /* FORCE DARK THEME ON ALL STREAMLIT ALERTS & NOTIFICATIONS */
    [data-testid="stAlertContainer"],
    [data-testid="stAlert"],
    div[data-testid="stAlert"] > div,
    div[data-baseweb="notification"],
    div[data-baseweb="notification"] > div {
        background-color: #0B1221 !important;
        background: #0B1221 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        border-color: #3B82F6 !important;
        border-left: 4px solid #D4FF24 !important;
        border-radius: 10px !important;
        opacity: 1 !important;
    }
    [data-testid="stAlertContainer"] *,
    [data-testid="stAlert"] *,
    div[data-baseweb="notification"] * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    .topbar-strip {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.5rem;
        background: #060A14;
        border: 1px solid rgba(21, 88, 201, 0.5);
        border-radius: 10px;
        padding: 0.6rem 1.1rem;
        margin-bottom: 1rem;
        font-size: 0.82rem;
        letter-spacing: 0.06em;
        text-transform: uppercase;
    }
    .topbar-brand { color: #D4FF24 !important; font-weight: 800; }
    .topbar-loom { color: #FFFFFF !important; font-weight: 600; }

    .editorial-hero {
        background: linear-gradient(120deg, rgba(3, 4, 7, 0.94) 45%, rgba(21, 88, 201, 0.35) 100%);
        border: 1px solid rgba(21, 88, 201, 0.55);
        border-left: 5px solid #D4FF24;
        border-radius: 16px;
        padding: 1.75rem 2.2rem;
        margin-bottom: 1.5rem;
    }
    .lime-badge {
        display: inline-block; background: #D4FF24; color: #030407 !important; font-weight: 800;
        font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase;
        padding: 0.25rem 0.75rem; border-radius: 6px; margin-bottom: 0.65rem;
    }
    .editorial-title {
        font-family: 'Cormorant Garamond', serif; font-size: 2.5rem; font-weight: 700;
        line-height: 1.05; color: #FFFFFF !important; margin: 0;
    }
    .editorial-title em { color: #D4FF24 !important; font-style: italic; }
    .editorial-sub { color: #FFFFFF !important; margin-top: 0.65rem; margin-bottom: 0; font-size: 0.98rem; max-width: 72ch; line-height: 1.55; }
    h2, h3 { color: #D4FF24 !important; font-weight: 700 !important; }
    label, .stMarkdown, .stMarkdown p, .stMarkdown li, [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p {
        color: #FFFFFF !important;
    }

    .step-header-card {
        background: #060A14;
        border: 1px solid #1558C9;
        border-radius: 12px;
        padding: 0.9rem 1.15rem;
        margin-bottom: 0.85rem;
    }
    .step-num { color: #D4FF24 !important; font-weight: 800; font-size: 0.95rem; }
    .step-sub { color: #CBD5E1 !important; font-size: 0.88rem; }

    .assistant-box {
        background: #0B1221;
        border: 1px solid #1558C9; border-top: 4px solid #D4FF24;
        border-radius: 14px; padding: 1.5rem; margin-bottom: 1rem;
    }
    .assistant-step-tag {
        color: #D4FF24 !important; font-size: 0.85rem; font-weight: 800; letter-spacing: 0.08em;
        text-transform: uppercase; margin-bottom: 0.45rem;
    }
    .assistant-question { color: #FFFFFF !important; font-size: 1.28rem; font-weight: 700; margin-bottom: 0.5rem; }
    .voice-mode-note { color: #FFFFFF !important; font-size: 0.98rem; font-style: italic; }
    .status-chip {
        display: inline-block; padding: 0.28rem 0.75rem; margin: 0.2rem 0.3rem 0.2rem 0;
        border-radius: 8px; font-size: 0.82rem; font-weight: 600;
        background: #0B1221; border: 1px solid #1558C9; color: #FFFFFF !important;
    }
    .status-chip-done { background: #142207; border: 1px solid #D4FF24; color: #D4FF24 !important; }

    /* INPUTS & TEXTAREAS */
    input[type="text"],
    input[type="password"],
    input[type="number"],
    textarea,
    div[data-baseweb="input"],
    div[data-baseweb="input"] > div,
    div[data-baseweb="textarea"],
    div[data-baseweb="textarea"] > div,
    div[data-testid="stNumberInput"] div[data-baseweb="input"],
    div[data-testid="stNumberInput"] div[data-baseweb="input"] > div,
    div[data-testid="stFileUploader"] > section {
        background-color: #0B1221 !important;
        background: #0B1221 !important;
        border-color: #3B82F6 !important;
        border-radius: 10px !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        caret-color: #D4FF24 !important;
        opacity: 1 !important;
    }

    div[data-baseweb="select"],
    div[data-baseweb="select"] > div,
    div[data-baseweb="select"] span,
    div[data-baseweb="select"] div,
    div[data-testid="stFileUploader"] span,
    div[data-testid="stFileUploader"] small {
        background-color: #0B1221 !important;
        border-color: #3B82F6 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        opacity: 1 !important;
    }

    ul[role="listbox"],
    div[data-baseweb="popover"] ul,
    div[data-baseweb="popover"] li {
        background-color: #0B1221 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    div[data-baseweb="popover"] li:hover {
        background-color: #1558C9 !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    textarea::placeholder,
    input::placeholder {
        color: #CBD5E1 !important;
        -webkit-text-fill-color: #CBD5E1 !important;
        opacity: 1 !important;
    }

    /* REAL ACTION BUTTONS ONLY */
    div.stButton > button[kind="primary"],
    div[data-testid="stDownloadButton"] > button {
        background: #D4FF24 !important; color: #030407 !important;
        -webkit-text-fill-color: #030407 !important; font-weight: 800 !important;
        font-size: 0.92rem !important; border: 1.5px solid #D4FF24 !important;
        border-radius: 10px !important; padding: 0.5rem 1.25rem !important;
    }
    div.stButton > button[kind="secondary"] {
        background: #0B1221 !important; color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important; border: 1px solid #3B82F6 !important;
        border-radius: 8px !important; padding: 0.45rem 1rem !important;
        font-weight: 600 !important; font-size: 0.88rem !important;
    }

    /* HORIZONTAL LANGUAGE RADIO BAR */
    div[data-testid="stRadio"] > div[role="radiogroup"] {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
    }
    div[data-testid="stRadio"] > div[role="radiogroup"] > label {
        background: #0B1221 !important;
        border: 1px solid #3B82F6 !important;
        border-radius: 8px !important;
        padding: 0.35rem 0.8rem !important;
        color: #FFFFFF !important;
    }

    /* CLEAN EDITORIAL TEXT & CARDS */
    .visual-card {
        background: #0B1221;
        border: 1px solid #3B82F6;
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 1rem;
    }
    .visual-badge {
        display: inline-block;
        background: #142207;
        border-left: 3px solid #D4FF24;
        color: #D4FF24 !important;
        font-size: 0.8rem;
        font-weight: 700;
        padding: 0.25rem 0.65rem;
        border-radius: 4px;
        margin-top: 0.5rem;
    }
    .cutout-note {
        color: #CBD5E1 !important;
        font-size: 0.88rem;
        margin-top: 0.45rem;
    }
    .storefront-panel {
        background: #0B1221;
        border: 1px solid #3B82F6;
        border-top: 4px solid #D4FF24;
        border-radius: 14px;
        padding: 1.6rem;
        color: #FFFFFF !important;
    }
    .storefront-shop {
        color: #D4FF24 !important;
        font-size: 0.85rem;
        font-weight: 800;
        letter-spacing: 0.08em;
        text-transform: uppercase;
    }
    .storefront-headline {
        color: #FFFFFF !important;
        font-size: 1.55rem;
        font-weight: 800;
        margin: 0.35rem 0 0.5rem 0;
    }
    .storefront-price {
        color: #D4FF24 !important;
        font-size: 1.35rem;
        font-weight: 800;
        margin-bottom: 0.75rem;
    }
    .spec-row {
        background: #060A14;
        border-left: 3px solid #D4FF24;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        margin-bottom: 0.7rem;
        color: #FFFFFF !important;
        font-size: 0.96rem;
        line-height: 1.6;
    }
    .upi-card {
        background: #0B1221;
        border: 1px solid #3B82F6;
        border-left: 4px solid #D4FF24;
        border-radius: 12px;
        padding: 1.25rem;
        margin-top: 1rem;
        color: #FFFFFF !important;
    }
    .upi-heading {
        color: #D4FF24 !important;
        font-size: 0.95rem;
        font-weight: 800;
        letter-spacing: 0.06em;
        margin: 0 0 0.5rem 0;
    }
    .share-card {
        background: #0B1221;
        border: 1px solid #3B82F6;
        border-left: 4px solid #D4FF24;
        border-radius: 12px;
        padding: 1.25rem;
        margin-top: 1.15rem;
        color: #FFFFFF !important;
    }
    .share-heading {
        color: #FFFFFF !important;
        font-size: 1.05rem;
        font-weight: 800;
        margin: 0 0 0.25rem 0;
    }
    a { color: #D4FF24 !important; font-weight: 700 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- SIDEBAR ---
st.sidebar.header("Connect")
raw_sidebar_key = st.sidebar.text_input(
    "Google AI Studio API Key",
    value=sanitize_api_key(os.getenv("GEMINI_API_KEY", "")),
    type="password",
)
cleaned_key = sanitize_api_key(raw_sidebar_key)
if raw_sidebar_key and cleaned_key != raw_sidebar_key.strip():
    st.sidebar.caption("Removed non-ASCII characters from API key.")

model_name = st.sidebar.text_input("Model name", value="gemini-3.5-flash-lite")
tts_model_name = st.sidebar.text_input(
    "Gemini voice (TTS) model",
    value="gemini-3.5-flash-lite",
    help="Unused by TTS fallback; kept for UI compatibility.",
)

# --- TOP BAR & HERO ---
st.markdown(
    """
    <div class="topbar-strip">
        <span class="topbar-brand">◆ BUNAKAR • STUDIO</span>
        <span class="topbar-loom">TANA · BANA · BUNA — WARP, WEFT, WOVEN</span>
    </div>
    <div class="editorial-hero">
        <div class="lime-badge">From Loom to Listing in 30 Seconds</div>
        <h1 class="editorial-title">Weave <em>Every</em> Thread.</h1>
        <p class="editorial-sub">Weavers make extraordinary handloom pieces yet lose value to middlemen because photographing, describing, pricing, and listing online takes time. Upload one saree photo for background removal and speak in your language to build a rich multilingual shop page with direct UPI.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- STUDIO WORKFLOW OVERVIEW (01 / 02 / 03 + AI LEDGER TOGGLE) ---
wf1, wf2, wf3, wf4 = st.columns([1, 1, 1, 1])
with wf1:
    st.markdown('<div class="step-header-card"><div class="step-num">01 · TAKE THE WARP</div><div class="step-sub">Upload saree photo & remove background</div></div>', unsafe_allow_html=True)
with wf2:
    st.markdown('<div class="step-header-card"><div class="step-num">02 · TELL THE WEFT</div><div class="step-sub">Speak in Odia, Tamil, Hindi, or English</div></div>', unsafe_allow_html=True)
with wf3:
    st.markdown('<div class="step-header-card"><div class="step-num">03 · WEAVE MY LISTING</div><div class="step-sub">Rich 4-language story + Direct UPI QR</div></div>', unsafe_allow_html=True)
with wf4:
    if st.button("AI Ledger / Cost View", type="secondary"):
        st.session_state.show_ai_ledger = not st.session_state.show_ai_ledger
        st.rerun()

if st.session_state.show_ai_ledger:
    m1, m2, m3 = st.columns(3)
    m1.metric("AI Ledger Cost", "₹0.00")
    m2.metric("Storefront Listings", str(st.session_state.listings_count))
    m3.metric("Gemini API Calls", str(st.session_state.total_ai_calls))

st.markdown("---")

# --- SECTION 1 (02 TELL THE WEFT): VOICE-FIRST AI GUIDED SELLER ASSISTANT ---
st.subheader("02 · Tell the Weft — Voice-First Guided Seller Assistant")

toggle_col1, toggle_col2 = st.columns([2, 2])
with toggle_col1:
    hide_text = st.toggle(
        "Voice-first mode (hide written question text)",
        value=st.session_state.hide_question_text,
    )
    st.session_state.hide_question_text = hide_text

with toggle_col2:
    lang_options = [
        ("ଓଡ଼ିଆ (Odia - India)", "or-IN"),
        ("தமிழ் (Tamil - India)", "ta-IN"),
        ("English (India)", "en-IN"),
        ("Hindi (India)", "hi-IN"),
    ]
    current_lang_idx = next(
        (i for i, (_, code) in enumerate(lang_options) if code == st.session_state.voice_lang), 0
    )
    lang_choice = st.selectbox(
        "Voice Language",
        options=lang_options,
        format_func=lambda item: item[0],
        index=current_lang_idx,
    )
    if lang_choice[1] != st.session_state.voice_lang:
        st.session_state.voice_lang = lang_choice[1]
        st.session_state.speak_nonce += 1
        st.rerun()

current_idx = st.session_state.guided_step
total_steps = len(GUIDED_STEPS)
st.progress(min((current_idx + (1 if st.session_state.guided_completed else 0)) / total_steps, 1.0))

if not st.session_state.guided_completed:
    step_info = GUIDED_STEPS[current_idx]
    step_key = step_info["key"]
    existing_val = st.session_state.guided_answers.get(step_key)
    active_lang = st.session_state.voice_lang
    spoken_line = step_info["prompts"].get(active_lang) or step_info["prompts"]["en-IN"]

    speak_key = (current_idx, active_lang, st.session_state.speak_nonce)
    should_play = st.session_state.last_spoken_key != speak_key
    tts_err = speak_aloud(
        spoken_line,
        st.session_state.speak_nonce,
        active_lang,
        should_play,
        cleaned_key,
        current_idx,
        tts_model_name.strip() or "gemini-3.5-flash-lite",
    )
    st.session_state.last_spoken_key = speak_key
    if should_play and tts_err:
        st.caption("Voice fallback notice: " + tts_err)

    question_block = (
        '<div class="voice-mode-note">🔊 Listening mode active — question spoken aloud instead of shown as text.</div>'
        if st.session_state.hide_question_text
        else f'<div class="assistant-question">{step_info["question"]}</div>'
    )

    st.markdown(
        f"""
        <div class="assistant-box">
            <div class="assistant-step-tag">{step_info['title']} • 🔊 Spoken Aloud ({active_lang})</div>
            {question_block}
        </div>
        """,
        unsafe_allow_html=True,
    )

    is_number = step_info["type"] == "number"
    widget_key = f"input_{step_key}"

    if widget_key not in st.session_state:
        if is_number:
            st.session_state[widget_key] = int(existing_val) if isinstance(existing_val, (int, float)) else 2500
        else:
            st.session_state[widget_key] = (
                existing_val if isinstance(existing_val, str) and existing_val != "Not provided" else ""
            )

    st.markdown("**🎤 Tap and Speak:** tap the mic, speak as long as you like, tap stop when done.")
    audio = st.audio_input("Record answer", key=f"audio_{current_idx}")

    if audio is not None:
        audio_bytes = audio.getvalue()
        audio_mime = getattr(audio, "type", None) or "audio/wav"
        audio_id = hashlib.sha256(audio_bytes).hexdigest()
        if audio_bytes and st.session_state.get(f"done_{current_idx}") != audio_id:
            if not cleaned_key:
                show_dark_notice("Enter a valid ASCII Google AI Studio API key in the sidebar first.", "error")
            else:
                with st.spinner("Writing down what you said..."):
                    try:
                        heard = transcribe_audio(
                            audio_bytes,
                            audio_mime,
                            cleaned_key,
                            model_name.strip() or "gemini-3.5-flash-lite",
                            LANG_NAMES.get(active_lang, "English"),
                            is_number,
                        )
                        if is_number:
                            digits = "".join(ch for ch in heard if ch.isdigit())
                            if digits:
                                st.session_state[widget_key] = int(digits)
                        elif heard:
                            st.session_state[widget_key] = heard
                        st.session_state[f"done_{current_idx}"] = audio_id
                    except Exception as e:
                        show_dark_notice(f"Could not transcribe: {e}", "error")

    if is_number:
        user_val = st.number_input(LABEL_NUMBER, min_value=0, step=100, key=widget_key)
    elif step_info["type"] == "textarea":
        user_val = st.text_area(LABEL_TEXT, placeholder=step_info["placeholder"], key=widget_key)
    else:
        user_val = st.text_input(LABEL_TEXT, placeholder=step_info["placeholder"], key=widget_key)

    def store_answer():
        if is_number:
            st.session_state.guided_answers[step_key] = user_val if user_val > 0 else "Not provided"
        else:
            cleaned = str(user_val).strip()
            st.session_state.guided_answers[step_key] = cleaned if cleaned else "Not provided"

    btn_col1, btn_col2, btn_col3, btn_col4, btn_col5 = st.columns([1.2, 1.1, 0.9, 1.3, 1.1])

    with btn_col1:
        if st.button("🔊 Speak Again", type="secondary", key=f"speak_{current_idx}"):
            st.session_state.speak_nonce += 1
            st.rerun()

    with btn_col2:
        if st.button("💾 Save Answer", type="secondary", key=f"save_{current_idx}"):
            store_answer()
            st.rerun()

    with btn_col3:
        if current_idx > 0:
            if st.button("← Back", type="secondary", key=f"back_{current_idx}"):
                st.session_state.guided_step -= 1
                st.session_state.speak_nonce += 1
                st.rerun()

    with btn_col4:
        next_label = "Finish ✓" if current_idx == total_steps - 1 else "Next →"
        if st.button(next_label, type="primary", key=f"next_{current_idx}"):
            store_answer()
            if current_idx < total_steps - 1:
                st.session_state.guided_step += 1
                st.session_state.speak_nonce += 1
            else:
                st.session_state.guided_completed = True
            st.rerun()

    with btn_col5:
        if st.button("Skip", type="secondary", key=f"skip_{current_idx}"):
            st.session_state.guided_answers[step_key] = "Not provided"
            if current_idx < total_steps - 1:
                st.session_state.guided_step += 1
                st.session_state.speak_nonce += 1
            else:
                st.session_state.guided_completed = True
            st.rerun()

else:
    show_dark_notice("All spoken questions completed! Tap below to review again or proceed below.", "success")
    if st.button("↺ Start Questions Again", type="secondary"):
        st.session_state.guided_completed = False
        st.session_state.guided_step = 0
        st.session_state.speak_nonce += 1
        st.rerun()

answers = st.session_state.guided_answers
summary_labels = [
    ("Weaver / Shop", answers.get("weaver_shop_name")),
    ("Product", answers.get("product_name")),
    ("Village", answers.get("village_name")),
    ("District", answers.get("district_name")),
    ("Fabric", answers.get("fabric_type")),
    ("Colour", answers.get("main_colour")),
    ("Price", f"₹{answers.get('price_inr')}" if isinstance(answers.get("price_inr"), (int, float)) else answers.get("price_inr")),
    ("Craft Notes", answers.get("weaving_notes")),
]

chips_html = ""
for label, val in summary_labels:
    if val and val != "Not provided":
        chips_html += f'<span class="status-chip status-chip-done">✓ {label}: {val}</span>'
    else:
        chips_html += f'<span class="status-chip">• {label}: Not provided</span>'

st.markdown(f"<div style='margin-top:0.5rem; margin-bottom:1rem;'>{chips_html}</div>", unsafe_allow_html=True)

st.markdown("---")

# --- SECTION 2 (01 TAKE THE WARP): SAREE PHOTO & UPI ---
st.subheader("01 · Take the Warp — Saree Photo & Weaver UPI")
photo_col1, photo_col2 = st.columns([1, 1])

with photo_col1:
    upi_id = st.text_input("Weaver UPI ID (for direct payment)", placeholder="e.g., weaver@upi")
    uploaded_photo = st.file_uploader("Upload Saree Photo", type=["jpg", "jpeg", "png"])

with photo_col2:
    if uploaded_photo is not None:
        raw_bytes = uploaded_photo.getvalue()
        cutout_bytes, cutout_note, has_alpha = remove_saree_background(raw_bytes)
        comp_a, comp_b = st.columns(2)
        with comp_a:
            st.image(raw_bytes, caption="Original Phone Photo", use_container_width=True)
        with comp_b:
            st.image(cutout_bytes, caption="Background-Removed Saree", use_container_width=True)
        st.markdown(f'<div class="cutout-note">{cutout_note}</div>', unsafe_allow_html=True)
    else:
        cutout_bytes = None
        show_dark_notice("Upload a clear saree photo so the app can remove its background and enrich your storefront details.", "info")

st.markdown("---")

# --- SECTION 3 (03 WEAVE MY LISTING): INSTANT MINI STOREFRONT & DIRECT UPI ---
st.subheader("03 · Weave My Listing — Shop Page & Direct UPI")

if st.button("Weave My Listing", type="primary"):
    cleaned_model = model_name.strip() or "gemini-3.5-flash-lite"

    if not cleaned_key:
        show_dark_notice("Please enter a valid ASCII Google AI Studio API key in the sidebar first.", "error")
    else:
        t0 = time.perf_counter()
        shop_display = answers.get("weaver_shop_name") or "Not provided"
        product_name_val = answers.get("product_name") or "Not provided"
        village_val = answers.get("village_name") or "Not provided"
        district_val = answers.get("district_name") or "Not provided"
        fabric_val = answers.get("fabric_type") or "Not provided"
        colour_val = answers.get("main_colour") or "Not provided"
        raw_price = answers.get("price_inr")
        price_num = int(raw_price) if isinstance(raw_price, (int, float)) else 0
        price_display = f"₹{price_num:,}" if price_num > 0 else "Not provided"
        notes_val = answers.get("weaving_notes") or "Not provided"

        details_payload = {
            "shop_display": shop_display,
            "product_name_val": product_name_val,
            "village_val": village_val,
            "district_val": district_val,
            "fabric_val": fabric_val,
            "colour_val": colour_val,
            "price_display": price_display,
            "notes_val": notes_val,
        }

        try:
            client = genai.Client(api_key=cleaned_key)
            saree_cutout = None
            cutout_verified = False
            if uploaded_photo is not None:
                saree_cutout, _, cutout_verified = remove_saree_background(uploaded_photo.getvalue())

            with st.spinner("Removing background & weaving rich multilingual shop page..."):
                translations = build_multilingual_storefront(
                    client, cleaned_model, saree_cutout, details_payload
                )

            elapsed_s = round(time.perf_counter() - t0, 1)
            st.session_state.listings_count += 1
            st.session_state.storefront_bundle = {
                "translations": translations,
                "cutout_bytes": saree_cutout,
                "cutout_verified": cutout_verified,
                "details": details_payload,
                "price_num": price_num,
                "upi_id": upi_id.strip(),
                "elapsed_s": elapsed_s,
            }
            st.session_state.storefront_lang = st.session_state.voice_lang
        except Exception as e:
            show_dark_notice(f"Could not generate storefront: {e}", "error")

bundle = st.session_state.storefront_bundle
if bundle:
    st.caption(f"Phone photo -> shop page in {bundle.get('elapsed_s', 0)}s")

    code_to_label = {code: label for label, code in STOREFRONT_LANGS}
    label_to_code = {label: code for label, code in STOREFRONT_LANGS}
    ordered_labels = [label for label, _ in STOREFRONT_LANGS]
    current_sf_label = code_to_label.get(st.session_state.storefront_lang, "English")

    selected_sf_label = st.radio(
        "Storefront Display Language",
        options=ordered_labels,
        index=ordered_labels.index(current_sf_label),
        horizontal=True,
        key="sf_lang_radio",
    )
    st.session_state.storefront_lang = label_to_code[selected_sf_label]

    active_sf_lang = st.session_state.storefront_lang
    bundle_translations = bundle.get("translations") or {}
    lang_pack = bundle_translations.get(active_sf_lang) or bundle_translations.get("en-IN") or {}
    price_info = bundle_translations.get("price_suggestion") or {}
    suggested_range = (price_info.get("range") or "").strip()
    suggested_reason = (price_info.get("reason") or "").strip()
    det = bundle["details"]

    left_sf, right_sf = st.columns([1.0, 1.45])

    with left_sf:
        if bundle.get("cutout_bytes"):
            st.markdown('<div class="visual-card">', unsafe_allow_html=True)
            st.image(bundle["cutout_bytes"], caption="Background-Removed Saree Cutout", use_container_width=True)
            badge_txt = "✓ Background Removed" if bundle.get("cutout_verified") else "✓ Cutout Preview Ready"
            st.markdown(f'<div class="visual-badge">{badge_txt}</div>', unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            show_dark_notice("No saree photo uploaded. Add a photo in Section 01 to show a background-removed saree preview.", "info")

    with right_sf:
        badge_line = lang_pack.get("badge") or f"01 · FROM THE LOOM • {det['village_val']}, {det['district_val']}"
        headline_txt = lang_pack.get("headline") or det["product_name_val"]
        story_txt = lang_pack.get("heritage_story") or "Authentic handloom creation crafted by the weaver."
        fabric_txt = lang_pack.get("fabric_line") or det["fabric_val"]
        color_txt = lang_pack.get("color_line") or det["colour_val"]
        notes_txt = lang_pack.get("notes_line") or det["notes_val"]
        origin_txt = lang_pack.get("origin_line") or f"{det['shop_display']} • {det['village_val']}, {det['district_val']}"
        buyer_txt = lang_pack.get("buyer_note") or "Direct handloom support with zero middlemen."

        price_guide_html = ""
        if suggested_range:
            reason_line = (
                f'<div style="font-size:0.86rem; color:#CBD5E1; margin-top:0.2rem;">{html_lib.escape(suggested_reason)}</div>'
                if suggested_reason
                else ""
            )
            price_guide_html = (
                f'<div class="spec-row" style="border-left-color:#3B82F6; margin-bottom:0.9rem;">'
                f'<strong>Suggested Fair Price Range:</strong> <span style="color:#D4FF24; font-weight:700;">{html_lib.escape(suggested_range)}</span>'
                f'{reason_line}'
                f'</div>'
            )

        st.markdown(
            f"""
            <div class="storefront-panel">
                <div class="storefront-shop">{html_lib.escape(badge_line)} • {html_lib.escape(det['shop_display'])}</div>
                <div class="storefront-headline">{html_lib.escape(headline_txt)}</div>
                <div class="storefront-price">{html_lib.escape(det['price_display'])}</div>
                {price_guide_html}
                <p style="color:#FFFFFF; margin-bottom:1rem; line-height:1.65;">{html_lib.escape(story_txt)}</p>
                <div class="spec-row"><strong>Weaver &amp; Loom Origin:</strong> {html_lib.escape(origin_txt)}</div>
                <div class="spec-row"><strong>Fabric, Yarn &amp; Weave:</strong> {html_lib.escape(fabric_txt)}</div>
                <div class="spec-row"><strong>Color, Border &amp; Motif Details:</strong> {html_lib.escape(color_txt)}</div>
                <div class="spec-row"><strong>Craftsmanship, Time &amp; Care:</strong> {html_lib.escape(notes_txt)}</div>
                <p style="color:#FFFFFF; margin-top:0.95rem; margin-bottom:0; line-height:1.65;"><em>{html_lib.escape(buyer_txt)}</em></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        cleaned_upi = bundle.get("upi_id", "")
        p_num = bundle.get("price_num", 0)
        upi_uri = ""
        qr_bytes = None
        if cleaned_upi:
            weaver_label = det["shop_display"] if det["shop_display"] != "Not provided" else "WEAVER"
            upi_params = {
                "pa": cleaned_upi,
                "pn": det["shop_display"] if det["shop_display"] != "Not provided" else "Bunakar Weaver",
                "cu": "INR",
            }
            if p_num > 0:
                upi_params["am"] = str(p_num)
            if det["product_name_val"] != "Not provided":
                upi_params["tn"] = det["product_name_val"][:50]
            upi_uri = "upi://pay?" + urllib.parse.urlencode(upi_params)

            if qrcode is not None:
                qr_img = qrcode.make(upi_uri)
                qr_buf = io.BytesIO()
                qr_img.save(qr_buf, format="PNG")
                qr_bytes = qr_buf.getvalue()

            amount_line = f"<div><strong>Amount:</strong> ₹{p_num:,}</div>" if p_num > 0 else ""
            qr_block_html = ""
            if qr_bytes:
                b64_qr_preview = base64.b64encode(qr_bytes).decode("utf-8")
                qr_block_html = (
                    f'<div style="margin-top:0.9rem;">'
                    f'<img src="data:image/png;base64,{b64_qr_preview}" alt="UPI QR Code" width="176" style="border-radius:8px; background:#FFFFFF; padding:6px;" />'
                    f'<div style="color:#CBD5E1; font-size:0.84rem; margin-top:0.35rem;">Scan with your phone UPI app (GPay / PhonePe / Paytm / BHIM)</div>'
                    f"</div>"
                )

            st.markdown(
                f"""
                <div class="upi-card">
                    <div class="upi-heading">PAY {html_lib.escape(weaver_label.upper())} DIRECTLY</div>
                    <div style="margin-bottom:0.35rem;"><strong>Direct Weaver UPI ID:</strong> <code>{html_lib.escape(cleaned_upi)}</code></div>
                    {amount_line}
                    <div style="color:#CBD5E1; font-size:0.84rem; margin-top:0.35rem;">Desktop browsers cannot open <code>upi://</code> payment apps directly—scan the QR code below with your phone or copy the UPI ID.</div>
                    {qr_block_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

        buyer_html = build_buyer_html(
            det=det,
            translations=bundle_translations,
            initial_lang=active_sf_lang,
            cutout_bytes=bundle.get("cutout_bytes"),
            cleaned_upi=cleaned_upi,
            upi_uri=upi_uri,
            qr_bytes=qr_bytes,
            suggested_range=suggested_range,
            suggested_reason=suggested_reason,
        )
        short_caption = build_short_buyer_caption(
            det, lang_pack, cleaned_upi=cleaned_upi, suggested_range=suggested_range
        )

        st.markdown(
            """
            <div class="share-card">
                <div class="share-heading">Share Buyer Page &amp; Caption</div>
                <div style="color:#CBD5E1; font-size:0.88rem; margin-bottom:0.6rem;">
                    Download the standalone HTML buyer page (includes mobile UPI app button, copy UPI button, QR code, and 4-language switcher) and share it with the short caption below.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            label="Download Interactive Buyer Page (.html)",
            data=buyer_html.encode("utf-8"),
            file_name="bunakar_buyer_page.html",
            mime="text/html",
            key="dl_buyer_html_stable",
        )
        st.code(short_caption, language="text")
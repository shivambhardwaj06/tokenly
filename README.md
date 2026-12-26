# Tokenly — AI-Powered Context & Token Optimizer

**Tokenly** turns screenshots, scanned images, and PDFs into clean, structured, token-efficient prompts for ChatGPT, Google Gemini, and Qwen — with a minimalist **Cobalt (`#0044D4`) / Matte Dark (`#121212`)** interactive physics canvas and private per-user authentication.

## Features

- **Interactive Tokenly Hero**: 60fps HTML5 Canvas geometric particle wave with floating pill badges (`OCR`, `JSON`, `Markdown`, `Vision AI`, `Prompt-Ready`, `Tokens`), cursor fluid splash, ripple bursts, dual theme switching, reactive `+`-glyph headline typography, and drag-and-drop upload anywhere on the hero.
- **Full-Stack Privacy & Auth**: Argon2id password hashing, `HttpOnly` JWT session cookies, rate limiting, per-user SQLite & disk isolation, RBAC admin aggregate overview, ephemeral no-history mode, right-to-erasure account deletion, and optional secret detection/redaction.
- **OCR & Optimization Pipeline**:
  - Multi-file upload (PNG, JPG, JPEG, PDF) with magic-byte, pixel-bomb, and page-count validation
  - Lazy `PaddleOCR` extraction + `PyMuPDF` PDF text-layer support
  - Editable extracted text editor with baseline comparison
  - Primary LLM: `Qwen/Qwen2.5-7B-Instruct` via Hugging Face Transformers (`AutoTokenizer` + `AutoModelForCausalLM`), plus explicit lossless rule-based fallback and optional modular adapters (`OpenAI`, `Gemini`, `NVIDIA NIM`, `Hugging Face API`)
  - Approximate token counting via `tiktoken` with cross-tokenizer disclaimer
  - Editable 5-part structured prompt generator with **Copy**, **Markdown (`.md`)**, and **JSON (`.json`)** export
  - Searchable per-user SQLite processing history

## Quick Start (Windows PowerShell)

```powershell
.\start.ps1
```

Or run manually in two terminals:

```powershell
# Terminal 1 — Backend
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

- **App**: `http://localhost:5173`
- **API Docs**: `http://127.0.0.1:8000/docs`

A local `.env` with a cryptographically generated `JWT_SECRET_KEY` is used (git-ignored). See `.env.example` for all options including `ALLOW_EXTERNAL_PROVIDERS`, `COOKIE_SECURE`, and optional local ML/OCR settings (`backend/requirements-ml.txt`).

## Important Notes

- **Token Estimation**: Counts use `tiktoken` (`cl100k_base` by default). Actual token counts differ across ChatGPT, Google Gemini, and Qwen tokenizers.
- **Local ML Requirements**: `Qwen/Qwen2.5-7B-Instruct` requires ~14 GB VRAM in fp16 (~5–6 GB with 4-bit quantization via `bitsandbytes`). `PaddleOCR` works best on Python 3.9–3.12.

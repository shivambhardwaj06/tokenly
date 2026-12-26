<div align="center">

# + Tokenly

**Turn images into pure tokens.**

Extract clean, structured, AI-ready context from screenshots, scanned images, and PDFs — with an interactive 60fps physics canvas, privacy-first authentication, and approximate token savings before you paste into ChatGPT, Google Gemini, or Qwen.

<p>
  <a href="https://tokenly-ai.vercel.app"><img src="https://img.shields.io/badge/Live_Demo-tokenly--ai.vercel.app-0044D4?style=for-the-badge&logo=vercel&logoColor=white" alt="Live Demo" /></a>
  <a href="https://github.com/shivambhardwaj06/tokenly"><img src="https://img.shields.io/badge/GitHub-tokenly-121212?style=for-the-badge&logo=github" alt="GitHub Repository" /></a>
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React_18-0044D4?style=for-the-badge&logo=react&logoColor=white" alt="React 18" />
  <img src="https://img.shields.io/badge/Tailwind_CSS-38BDF8?style=for-the-badge&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/Qwen2.5--7B-6C5CE7?style=for-the-badge" alt="Qwen2.5-7B-Instruct" />
  <img src="https://img.shields.io/badge/PaddleOCR-2932E1?style=for-the-badge" alt="PaddleOCR" />
</p>

<p>
  <a href="#-why-tokenly">Why Tokenly</a> •
  <a href="#-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-api-overview">API</a> •
  <a href="#-deployment">Deployment</a> •
  <a href="#-security--privacy">Security</a>
</p>

</div>

---

## ✨ Why Tokenly?

Developers, students, and researchers constantly drop raw screenshots of code, stack traces, lecture slides, and error logs into AI models. Re-typing them takes forever — and pasting messy OCR output wastes context window and tokens.

**Tokenly** automates that entire loop in one calm, fast, privacy-first workspace:

1. **Drop** any PNG, JPG, JPEG, or PDF straight onto the hero canvas.
2. **Extract** layout-aware text with `PaddleOCR` (or `PyMuPDF` for text-layer PDFs).
3. **Review & edit** the extracted text while keeping your original baseline intact.
4. **Optimize** with `Qwen2.5-7B-Instruct` (or a transparent lossless cleaner when GPU weights aren't loaded) — optionally redacting leaked secrets.
5. **Compare** approximate token savings via `tiktoken`, export as **Markdown (`.md`)** or **JSON (`.json`)**, and copy a crisp 5-part prompt straight into your favorite AI model.

> **Important honesty note:** Token counts are **approximate estimates** computed with `tiktoken` (`cl100k_base` by default). Actual token counts vary across ChatGPT, Google Gemini, and Qwen because each model family uses a different tokenizer. Tokenly displays this distinction clearly everywhere metrics appear.

---

## 🚀 Features

### 🎨 Interactive Frontend Experience
- **Dual High-Contrast Themes**: Smoothly toggle between **Cobalt Mode** (`#0044D4`, black pill CTA) and **Matte Dark Mode** (`#121212`, white pill CTA) via the navbar icon or by clicking any empty spot on the canvas.
- **60fps HTML5 Canvas Physics Wave**: Fluid bed of crisp white geometric micro-particles (circles, squares, triangles, `+` crosses) with 6 floating pill badges (`OCR`, `JSON`, `Markdown`, `Vision AI`, `Prompt-Ready`, `Tokens`), cursor repulsion, ripple bursts, and `prefers-reduced-motion` support.
- **Reactive Hero Typography**: Letters gently elevate and momentarily flash into geometric `+` glyphs on hover or when splashed by airborne particles.
- **Seamless Drag-and-Drop**: Drop images or PDFs anywhere on the hero to launch straight into extraction (queued automatically if you sign in first).
- **7-View Studio Workspace**: Dashboard, Upload Files, Extracted Text Editor (with baseline compare & sample loader), Optimization Settings, Token Usage Analysis, Generated Prompt Builder (`.md` / `.json` export & copy), and searchable Processing History.

### 🧠 Extraction, Optimization & Token Pipeline
- **Multi-File Upload & Validation**: Supports PNG, JPG, JPEG, and PDF with magic-byte checks, image pixel-bomb protection, PDF page-count limits, and batch size caps.
- **OCR Engine (`PaddleOCR`)**: Lazy-loaded wrapper that sorts bounding boxes into natural reading order and preserves paragraph spacing, code indentation, and heading hints. Uses `PyMuPDF` directly for selectable-text PDFs.
- **Primary LLM (`Qwen/Qwen2.5-7B-Instruct`)**: Uses Hugging Face Transformers (`AutoTokenizer` and `AutoModelForCausalLM`) with configurable device, dtype, offload folder, and optional 4-bit quantization (`bitsandbytes`).
- **Modular Provider Architecture**: Zero paid APIs required to start. Optional adapters included for **OpenAI**, **Google Gemini**, **NVIDIA NIM**, and **Hugging Face Inference API** — configured strictly via environment variables.
- **Meaning-Preservation Guardrails**: Warns if numeric values or URLs disappear during optimization. Summarization is strictly **opt-in** (disabled by default).
- **Transparent Fallback**: When local 7B weights aren't installed or hardware memory is tight, Tokenly can explicitly run a deterministic, lossless rule-based cleaner and label the result clearly — never pretending to be an LLM.
- **Structured 5-Part Prompt Generator**: Builds editable prompts containing **Context**, **Extracted Information**, **Question / Task**, **Constraints**, and **Expected Output Format**.

### 🔐 Privacy, Auth & Authorization
- **Argon2id + `HttpOnly` JWT Cookies**: Passwords hashed with Argon2id (`argon2-cffi`); tokens stored in `HttpOnly` cookies (never `localStorage`) with rate limiting and generic login errors.
- **Strict Per-User Isolation**: Every uploaded file, history record, and dashboard metric is scoped by `user_id` derived from the verified server session (`WHERE id = ? AND user_id = ?`). Files live inside isolated `backend/uploads/<user_id>/` directories.
- **Role-Based Access Control (RBAC)**: First account on a fresh DB receives `admin`; subsequent accounts receive `user`. The admin overview exposes **aggregate counts only** — never another user's private text or prompts.
- **Secret Detection & Optional Redaction**: Detects likely OpenAI keys, Google API keys, AWS keys, GitHub tokens, JWTs, bearer tokens, private keys, and inline passwords — warning by default and redacting cleanly on toggle.
- **Ephemeral No-History Mode**: Disable *"Save sessions to private history"* when working with sensitive screenshots.
- **Right-to-Erasure**: `DELETE /api/auth/me` cascades all database rows and permanently deletes that user's uploaded files from disk.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U["Image / PDF Drop<br/>(React + Canvas UI)"] --> A["FastAPI Backend<br/>(Argon2id + HttpOnly JWT)"]
    A --> V["Validation & Isolation<br/>(Magic Bytes · Pixel/Page Caps)"]
    V --> O["OCR Service<br/>(PaddleOCR / PyMuPDF)"]
    O --> E["Editable Text Review<br/>(Original Baseline Preserved)"]
    E --> P["Privacy Scanner<br/>(Optional Secret Redaction)"]
    P --> L["Optimizer Registry<br/>(Qwen2.5-7B · Fallback · Cloud APIs)"]
    L --> T["Token Estimator<br/>(tiktoken · Approximate)"]
    T --> G["5-Part Prompt Builder<br/>(Copy · .md · .json)"]
    G --> H[("SQLite History<br/>(Scoped per user_id)")]
```

---

## 📂 Project Structure

```text
tokenly/
├── .env.example                 # Root backend environment template
├── .gitignore
├── render.yaml                  # One-click Render Blueprint (backend)
├── start.ps1                    # Windows PowerShell launcher (backend + frontend)
├── backend/
│   ├── requirements.txt         # Core lightweight deps (works without GPU)
│   ├── requirements-ml.txt      # Optional heavy ML/OCR deps (torch, transformers, paddleocr)
│   └── app/
│       ├── main.py              # FastAPI app, CORS, security headers, exception handlers
│       ├── core/                # config.py, security.py (Argon2id/JWT/RBAC), exceptions.py
│       ├── db/                  # database.py (WAL + FK), users.py, history.py
│       ├── schemas/             # Pydantic request/response contracts (api.py)
│       ├── api/                 # auth.py, health.py, files.py, optimize.py, history.py
│       └── services/
│           ├── file_service.py      # Isolated per-user uploads & safety validation
│           ├── ocr_service.py       # PaddleOCR + PyMuPDF layout reconstruction
│           ├── privacy_service.py   # Secret detection & redaction
│           ├── token_service.py     # tiktoken estimator & savings formula
│           ├── prompt_service.py    # 5-part structured prompt generator
│           ├── optimizer_service.py # Orchestration, guardrails, history persistence
│           └── providers/           # base, registry, qwen_local, heuristic, openai, gemini, nvidia_nim, huggingface
└── frontend/
    ├── vercel.json              # Vercel Vite config, SPA rewrite, security headers
    ├── .env.example             # Frontend env template (VITE_API_BASE_URL)
    ├── tailwind.config.js
    └── src/
        ├── App.jsx              # Dual-theme hero, drag-and-drop, workspace overlay
        ├── api/client.js        # Fetch wrapper with credentials: 'include' & 401 redirect
        ├── components/          # ParticleField, ReactiveHeadline, Sidebar, StatCard, StatusBanner, Toast
        └── views/               # Auth, Dashboard, Upload, ExtractedText, OptimizationSettings,
                                 # TokenAnalysis, GeneratedPrompt, History
```

---

## ⚡ Quick Start

### Prerequisites
- **Python** `3.10+` (Note: `PaddleOCR` supports Python `3.9–3.12` best)
- **Node.js** `18+` & `npm`

### 1. Clone & Configure Environment

```bash
git clone https://github.com/shivambhardwaj06/tokenly.git
cd tokenly
cp .env.example .env
```

Generate a strong `JWT_SECRET_KEY` and add it to `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

*(Never commit `.env` or hardcode API keys.)*

### 2. Run on Windows (One Command)

```powershell
.\start.ps1
```

### 3. Or Run Manually

**Terminal 1 — Backend (FastAPI)**

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend (React + Vite)**

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** · API docs at **`http://127.0.0.1:8000/docs`**.

> 💡 **Want to test immediately without installing ML weights?**  
> Click **Try Tokenly → Create Account**, open **Extracted Text**, hit **Load Sample**, and run **Optimize Text**. You'll see lossless cleanup, secret scanning, `tiktoken` savings, and `.md`/`.json` export in seconds.

### 4. Optional: Enable Local `Qwen2.5-7B-Instruct` & `PaddleOCR`

On hardware with sufficient memory (~14 GB VRAM in fp16, or ~5–6 GB VRAM with 4-bit quantization via `bitsandbytes`):

```bash
pip install -r backend/requirements-ml.txt
```

Then set `DEFAULT_LLM_PROVIDER=local_qwen` (and optionally `LLM_LOAD_IN_4BIT=true`) in `.env`.

---

## 🔢 Token Savings Formula

```text
Token Savings (%) = ((Original Tokens - Optimized Tokens) / Original Tokens) × 100
```

Computed with `tiktoken` (`cl100k_base` by default). Actual token counts differ across ChatGPT, Google Gemini, and Qwen tokenizers.

---

## 🔌 API Overview

All workspace endpoints require a valid session cookie (or `Authorization: Bearer <token>`) and are strictly scoped to the signed-in user.

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Non-sensitive health check & engine readiness |
| `POST` | `/api/auth/register` | Public | Create account & set `HttpOnly` session cookie |
| `POST` | `/api/auth/login` | Public | Sign in (rate-limited, generic error) |
| `POST` | `/api/auth/logout` | Public | Clear session cookie |
| `GET` | `/api/auth/me` | User | Get current user profile |
| `DELETE` | `/api/auth/me` | User | Delete account, cascaded history & disk files |
| `GET` | `/api/admin/overview` | Admin | Aggregate counts only (no private content) |
| `GET` | `/api/dashboard` | User | Per-user KPIs & recent sessions |
| `GET` | `/api/providers` | User | List configured optimization providers |
| `POST` | `/api/files/upload` | User | Upload validated PNG/JPG/JPEG/PDF files |
| `GET` / `DELETE` | `/api/files` · `/api/files/{id}` | User | List or delete your own uploaded files |
| `POST` | `/api/files/ocr` | User | Extract text via PaddleOCR / PyMuPDF |
| `POST` | `/api/optimize` | User | Optimize text, scan/redact secrets, analyze tokens |
| `POST` | `/api/tokens/analyze` | User | Compare approximate token/char/word/line counts |
| `POST` | `/api/prompt/generate` | User | Build structured 5-part prompt |
| `GET` / `PATCH` / `DELETE` | `/api/history` · `/api/history/{id}` | User | Manage your private processing history |

---

## ⚙️ Key Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Set `production` to enforce mandatory `JWT_SECRET_KEY` |
| `JWT_SECRET_KEY` | *(ephemeral in dev)* | Signing key for JWT session cookies |
| `COOKIE_SECURE` | `false` | Set `true` behind HTTPS in production |
| `COOKIE_SAMESITE` | `lax` | Set `none` (+ `COOKIE_SECURE=true`) for cross-origin deploys |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed origins (never `*`) |
| `DEFAULT_LLM_PROVIDER` | `local_qwen` | `local_qwen` \| `heuristic` \| `openai` \| `gemini` \| `nvidia_nim` \| `huggingface` |
| `ALLOW_HEURISTIC_FALLBACK` | `true` | Explicitly fall back to lossless cleaner if LLM unavailable |
| `ALLOW_EXTERNAL_PROVIDERS` | `true` | Set `false` to block all third-party cloud LLM calls |
| `ALLOW_PUBLIC_REGISTRATION` | `true` | Set `false` to close public sign-ups |
| `MAX_UPLOAD_MB` / `MAX_PDF_PAGES` | `20` / `30` | Upload & PDF resource guardrails |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` / `NVIDIA_NIM_API_KEY` / `HF_API_TOKEN` | *(empty)* | Optional external provider credentials |
| `VITE_API_BASE_URL` | *(empty = Vite proxy)* | Frontend env var pointing to your deployed backend URL |

---

## ☁️ Deployment

### Backend → Render (One-Click Blueprint)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/shivambhardwaj06/tokenly)

Uses [`render.yaml`](render.yaml) (`rootDir: backend`, Python `3.11.11`, health check `/api/health`, auto-generated `JWT_SECRET_KEY`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`).

- **Note on Free Tier**: `DEFAULT_LLM_PROVIDER` defaults to `heuristic` because Render free tier (512 MB RAM) cannot hold local 7B weights. Add an external API key (e.g., `GEMINI_API_KEY`) to enable LLM optimization. Local SQLite storage on Render's free tier is ephemeral across restarts — attach a Persistent Disk or migrate to PostgreSQL for durable production storage.

### Frontend → Vercel

Import [`shivambhardwaj06/tokenly`](https://vercel.com/new/import?s=https://github.com/shivambhardwaj06/tokenly) with:
- **Root Directory**: `frontend`
- **Framework Preset**: `Vite`
- **Environment Variable**: `VITE_API_BASE_URL` = your live Render URL (e.g., `https://tokenly-backend.onrender.com`, no trailing slash)

Then add your live Vercel URL (e.g., `https://tokenly.vercel.app`) to `CORS_ORIGINS` in Render so cross-origin `HttpOnly` auth cookies work cleanly.

---

## 🔐 Security & Privacy Notes

Tokenly includes strong defaults out of the box (Argon2id hashing, `HttpOnly` cookies, per-user IDOR isolation, RBAC, rate limiting, decompression-bomb guards, secret detection/redaction, and right-to-erasure). Before operating a large multi-tenant public instance, also consider:
- Migrating SQLite → PostgreSQL and attaching encrypted object storage with auto-TTL purge for uploaded images.
- Adding Redis-backed rate limiting, short-lived access tokens + rotating refresh tokens, and explicit CSRF double-submit tokens.
- Adding email verification and seeding admin accounts explicitly via CLI rather than first-user bootstrap.

---

## 🗺️ Roadmap

- [ ] Optional auto-delete of raw uploaded images immediately after OCR extraction
- [ ] Token count comparison previews across multiple encodings (`o200k_base`, `cl100k_base`)
- [ ] PostgreSQL + S3-compatible storage backend adapter
- [ ] Email verification & password reset flow
- [ ] Browser extension / clipboard screenshot paste (`Ctrl+V` straight onto the Tokenly canvas)

---

## 🤝 Contributing

Contributions, bug reports, and feature ideas are warmly welcome!

1. Fork the repo
2. Create a feature branch (`git checkout -b feat/awesome-idea`)
3. Commit your changes (`git commit -m "feat: add awesome idea"`)
4. Push & open a Pull Request

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for details.

<div align="center">
  <br />
  Built with care by <a href="https://github.com/shivambhardwaj06">@shivambhardwaj06</a> · Keep your context clean &amp; your tokens light.
</div>

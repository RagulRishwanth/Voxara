# Voxara — Intelligence behind voice.

**Voxara** is an AI-powered, voice-first sales intelligence platform built for insurance advisors. It converts live multilingual customer consultations into structured customer requirements, product-grounded meeting intelligence, follow-up drafts, and dual professional PDF reports — an internal **Agent Report** and a clean **Customer Consultation Summary** — all from a single LLM analysis call.

---

## Product Overview

Insurance advisors conduct detailed, code-mixed conversations (Tamil + English, Hindi + English, and other Indian languages) covering family demographics, medical disclosures, budgets, and multiple insurance plans. Manually writing meeting notes, checking official policy terms, tracking follow-ups, and creating separate customer-safe summaries is slow and error-prone.

**Voxara** automates the entire workflow end-to-end while keeping the advisor in full control:
- Captures consent-verified meeting audio directly in desktop or mobile browsers (or uploaded audio files).
- Transcribes code-mixed speech accurately across both short and long meetings.
- Grounds AI analysis against **verified, relational insurance product records** (Zero-RAG, no vector hallucinations).
- Generates both an **Agent Intelligence PDF** and a **Customer Consultation Summary PDF** from the same single analysis.

---

## Key Features

- **Consent-First Voice Recording & Audio Retention**: Browser `MediaRecorder` with a live Web Audio API waveform, pause/resume/cancel controls, IndexedDB crash recovery, and audio upload (`.aac`, `.mp3`, `.wav`, `.m4a`, `.webm`, `.ogg`, `.opus`).
- **Automatic Customer-Wise Meeting Numbering**: Independent meeting sequences (`Meeting 01`, `Meeting 02`, ...) per customer, allocated only when real audio is submitted.
- **Multilingual Speech-to-Text**: Default **Sarvam AI (`saaras:v4`)** Sync + Batch API routing, plus optional user-configured custom STT providers (`OpenAI Whisper`, `Groq Whisper`, `Deepgram Nova`, or OpenAI-compatible endpoints).
- **Grounded Conversation Intelligence**: Default **Google Gemini (`google-genai`)** single-pass structured JSON extraction, plus optional custom LLM providers (`OpenAI`, `Anthropic Claude`, `Groq`, `OpenRouter`, or OpenAI-compatible endpoints).
- **Structured Product Intelligence (Zero-RAG)**: Parses official insurer PDFs from `data/product_pdfs/` into relational tables with human-in-the-loop approval before use in meeting analysis.
- **Dual PDF Generation (Agent + Customer)**: Generates two distinct, professionally designed Unicode/Tamil-capable PDFs from the same single Gemini analysis — zero extra LLM calls — dynamically branded with the advisor's **Agency Name**.
- **Per-User Encrypted API Keys & Multi-Tenant Isolation**: Every advisor account has strictly isolated customers, meetings, reports, Light/Dark theme preferences, and Fernet-encrypted API credentials.

---

## Technology Stack

- **Frontend**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Lucide Icons, Space Grotesk + Inter typography.
- **Backend**: FastAPI, Uvicorn, Python 3.12, Pydantic v2, ReportLab (with Noto/Lohit Tamil Unicode fonts), Cryptography (Fernet), PyMuPDF / pdfplumber / pypdf.
- **AI Providers**: Sarvam AI (`saaras:v4`), Google Gemini (`google-genai`), plus pluggable custom Voice & LLM providers.
- **Database & Storage**: Zero-config SQLite + local persistent volumes for Docker/local dev; Supabase PostgreSQL + Storage for cloud production.

---

## Project Architecture

Voxara is structured as **two independent deployable services**:

```text
┌──────────────────────────────────────────────────────────┐
│  Frontend Service (Next.js 15 — Vercel or Docker :3000)  │
│  Calls backend via NEXT_PUBLIC_API_BASE_URL              │
└────────────────────────────┬─────────────────────────────┘
                             │ REST API (HTTPS / HTTP)
                             ▼
┌──────────────────────────────────────────────────────────┐
│  Backend Service (FastAPI — Render/Railway/Docker :8000) │
│  ├── Auth & Multi-Tenant Isolation                       │
│  ├── Per-User Fernet-Encrypted API Key Vault             │
│  ├── Sarvam AI / Custom Voice Transcription              │
│  ├── Gemini / Custom LLM Structured Analysis (1 call)    │
│  ├── Zero-RAG Relational Product Intelligence            │
│  ├── Dual ReportLab PDF Engine (Agent + Customer PDFs)   │
│  └── SQLite/Volumes (Local/Docker) or Supabase (Prod)    │
└──────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```text
Voxara/
├── backend/
│   ├── app/                  # FastAPI routes, services, schemas, SQLite/Supabase repos
│   ├── Dockerfile            # Python 3.12-slim + Tamil Unicode fonts
│   ├── requirements.txt      # Backend Python dependencies
│   └── .env.example          # Backend environment template
├── frontend/
│   ├── src/                  # Next.js App Router pages, components, API client, types
│   ├── public/               # voxara-logo.png, manifest.webmanifest
│   ├── Dockerfile            # Multi-stage Node 20 Alpine production build
│   ├── package.json          # Frontend dependencies & build scripts
│   ├── package-lock.json
│   ├── next.config.ts
│   ├── .dockerignore
│   └── .env.example          # Frontend environment template
├── data/
│   └── product_pdfs/         # Official insurer brochures for Product Intelligence
├── supabase/
│   └── migrations/           # PostgreSQL / Supabase schema migrations (001–007)
├── docker-compose.yml        # Single-command full-stack Docker setup
├── .dockerignore
├── .gitignore
├── .env.example              # Root environment template (placeholder values only)
└── README.md
```

---

## Docker Deployment (Single Command — No `.env` Required)

You do **not** need a `.env` file or any API keys to launch Voxara with Docker:

```bash
docker compose up --build
```

| Service | URL | Port Mapping |
| --- | --- | --- |
| **Voxara Web App (Frontend)** | http://localhost:3000 | `3000:3000` |
| **Voxara API & Swagger Docs** | http://localhost:8000/docs | `8000:8000` |
| **Backend Health Check** | http://localhost:8000/api/health | `8000:8000` |

### Demo Advisor Login
1. Open http://localhost:3000 (redirects to `/login`).
2. Click **Fill Demo Advisor Credentials** (`agent@insurevoice.in` / `InsureVoice@2026`) or register a new advisor account with your own Agency Name.
3. Click **Sign In** — the main dashboard loads immediately without API keys.

---

## Local Development (Without Docker)

### Prerequisites
- Python 3.11+ (3.12 recommended)
- Node.js 20+ and npm

```bash
# Terminal 1 — Backend (Port 8000)
python -m venv venv
# Windows PowerShell: .\venv\Scripts\Activate.ps1  |  macOS/Linux: source venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Frontend (Port 3000)
cd frontend
npm install
npm run dev
```

---

## Frontend Deployment on Vercel

The Next.js frontend is designed to deploy independently on **Vercel** while connecting to your hosted FastAPI backend.

1. Import this repository into [Vercel](https://vercel.com/new).
2. Set **Root Directory** to `frontend`.
3. Keep Framework Preset as **Next.js** (build command `npm run build`, install command `npm ci`).
4. Add the following **Environment Variable** in Vercel Project Settings:

| Variable | Value |
| --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | `https://your-backend-domain.example.com` *(no trailing slash)* |

5. Deploy. Ensure your hosted backend's `FRONTEND_URL` environment variable includes your Vercel domain (e.g. `https://voxara.vercel.app`) for CORS.

---

## Backend Deployment Requirements

The FastAPI backend is a stateful Python service (handling long-running background transcription/analysis jobs, ReportLab PDF generation, and file storage) and should be deployed on a container-friendly host such as **Render**, **Railway**, **Fly.io**, or **Google Cloud Run** using `backend/Dockerfile` with the repository root as the Docker build context.

Required production backend configuration:
- **Container**: Build with `backend/Dockerfile` (includes Python 3.12 + Tamil Unicode fonts + `data/product_pdfs/`).
- **Port**: `8000` (`uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000`).
- **Health Check**: `GET /api/health`.
- **Environment Variables**:
  - `APP_ENV=production`
  - `FRONTEND_URL=https://your-vercel-app.vercel.app`
  - `API_KEY_ENCRYPTION_SECRET=<strong-random-32+-char-secret>`
  - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` (recommended for cloud persistence; apply SQL files in `supabase/migrations/` in order `001` through `007`).

---

## Environment Variable Configuration

See [.env.example](.env.example), [backend/.env.example](backend/.env.example), and [frontend/.env.example](frontend/.env.example) for all available variables.

- **No `.env` file is required** to start Voxara in Docker or local development.
- `SARVAM_API_KEY` and `GEMINI_API_KEY` are **optional at startup** — missing keys never block login or dashboard access.

---

## In-App API Key Configuration

Advisors configure their own API keys securely inside the app:
1. Navigate to **Settings & API keys** (`/profile`).
2. Enter your **Sarvam AI** key (speech-to-text) and **Google Gemini** key (conversation intelligence), then click **Test Connection**.
3. Optionally expand **Custom Keys** to configure alternative Voice (`OpenAI Whisper`, `Groq Whisper`, `Deepgram Nova`) or LLM (`OpenAI`, `Anthropic Claude`, `Groq`, `OpenRouter`, or OpenAI-compatible) providers.
4. All credentials are encrypted server-side with Fernet (`cryptography`) and strictly isolated per advisor account.

---

## Database, Storage & Product Intelligence Assets

- **Docker Persistence**: `docker-compose.yml` mounts two named volumes (`voxara_data` → `/app/backend/data` for SQLite; `voxara_storage` → `/app/backend/storage` for audio and PDFs) so all data survives `docker compose restart`.
- **Product Intelligence Assets**: Official insurer PDFs in `data/product_pdfs/` are copied into `/app/data/product_pdfs/` during the backend Docker build so Product Intelligence imports work immediately in containerized deployments.

---

## Troubleshooting

- **Ports `3000` or `8000` already in use**: Stop any local `uvicorn` or `next dev` server before running `docker compose up --build`.
- **Frontend cannot reach backend in production**: Verify `NEXT_PUBLIC_API_BASE_URL` in Vercel points to your HTTPS backend URL and that `FRONTEND_URL` on the backend matches your Vercel origin.
- **Microphone recording unavailable**: Browsers require `http://localhost:3000` or HTTPS for `getUserMedia`. Use **Upload Audio Recording** as an alternative.
- **Reset Docker volumes**: Run `docker compose down -v` to clear local SQLite and storage volumes for a fresh start.

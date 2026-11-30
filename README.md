<p align="center">
  <img
    src="data/artifacts/Voxara%20Voice%20Intelligence%20Banner%20(1).png"
    alt="Voxara - Intelligence Behind Voice"
    width="100%"
  />
</p>

<p align="center">
  <a href="https://voxara-sigma.vercel.app/">
    <img src="https://img.shields.io/badge/Live%20Demo-Voxara-0B84F3?style=for-the-badge&logo=vercel&logoColor=white" alt="Live Demo" />
  </a>
  <a href="https://github.com/RagulRishwanth/Voxara">
    <img src="https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github" alt="GitHub Repository" />
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Next.js-15-black?logo=next.js" />
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Sarvam%20AI-Speech%20Recognition-00A884" />
  <img src="https://img.shields.io/badge/Google%20Gemini-AI%20Analysis-4285F4?logo=google" />
  <img src="https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white" />
</p>

---

## Overview

Voxara is an AI-powered, voice-first sales intelligence platform designed to simplify and streamline the workflow of insurance advisors and small insurance agencies.

Insurance consultations frequently involve lengthy conversations covering customer requirements, family details, financial preferences, medical disclosures, coverage expectations, and follow-up discussions. Converting these conversations into structured records and actionable insights manually can be time-consuming and inconsistent.

Voxara transforms customer consultations into structured business intelligence through an integrated voice-to-insight workflow.

The platform captures meeting audio with customer consent, transcribes multilingual conversations using Sarvam AI, and analyses the resulting transcript using Google Gemini. It extracts relevant customer information, identifies insurance requirements, connects insights with structured insurance product information, and generates professional meeting documentation.

Every completed consultation can produce two reports:

- **Agent Intelligence Report:** Detailed internal documentation containing customer requirements, conversation insights, buying intent, product considerations, and recommended next steps.
- **Customer Consultation Summary:** A customer-friendly document presenting consultation highlights and relevant information.

Both reports are generated from the same structured AI analysis, avoiding an additional LLM analysis call.

## Application Preview

### Dashboard

The dashboard provides a consolidated overview of customer interactions, meeting activity, pending follow-ups, and high-intent leads.

<p align="center">
  <img src="data/artifacts/Homepage.png" alt="Voxara Dashboard" width="100%" />
</p>

### Meeting Recording

Voxara provides a dedicated meeting interface for recording customer consultations directly through the browser or uploading an existing audio recording.

Before recording, the advisor must confirm that the customer has explicitly consented to audio recording and AI-assisted documentation.

<p align="center">
  <img src="data/artifacts/Recording.png" alt="Voxara Meeting Recording Interface" width="100%" />
</p>

### API Configuration

Advisors can configure their own Sarvam AI and Google Gemini API credentials through the application settings.

Credentials are encrypted on the backend and associated with the respective advisor account.

<p align="center">
  <img src="data/artifacts/ApiKeys.png" alt="Voxara API Configuration" width="100%" />
</p>

---

## 🎬 Project Demo

Watch Voxara in action! This demonstration showcases the end-to-end workflow, from customer meeting capture and multilingual transcription to AI-powered conversation analysis, product intelligence, and automated report generation.

[![Voxara – Intelligence Behind Voice](https://img.youtube.com/vi/QZ8Fc55obUI/maxresdefault.jpg)](https://youtu.be/QZ8Fc55obUI)

**▶ [Watch the Full Demo on YouTube](https://youtu.be/QZ8Fc55obUI)**

## Key Features

### 1. Consent-First Voice Recording

- Browser-based audio recording.
- Live audio waveform visualization.
- Recording controls for starting, pausing, resuming, and cancelling.
- Customer consent confirmation before recording.
- Support for uploading existing audio recordings.
- Support for common formats such as AAC, MP3, WAV, M4A, and WebM.

### 2. Multilingual Speech-to-Text

Voxara integrates Sarvam AI for speech recognition and transcription.

- Multilingual customer conversation transcription.
- Support for code-mixed conversations, including Tamil and English.
- Sarvam Saaras v4 transcription.
- Synchronous and batch transcription workflows.
- Support for short and long consultation recordings.

### 3. AI-Powered Conversation Intelligence

Google Gemini analyses the transcribed conversation and converts unstructured dialogue into structured customer intelligence.

The analysis identifies:

- Customer insurance requirements.
- Family and demographic information.
- Budget and affordability preferences.
- Coverage expectations.
- Relevant customer disclosures and preferences.
- Buying intent and decision readiness.
- Customer concerns and objections.
- Important discussion points.
- Recommended next steps and follow-up actions.

### 4. Insurance Product Intelligence

Voxara incorporates a structured insurance product intelligence system to connect customer requirements with relevant insurance product information.

- Processes official insurance product brochures and PDFs.
- Extracts relevant plan information into structured records.
- Maintains product details in relational database tables.
- Supports product information review and management.
- Makes structured product information available during analysis.

The implementation uses structured relational product data rather than relying on vector-based retrieval for product information.

### 5. Automatic Customer-Wise Meeting Numbering

Every customer maintains an independent meeting sequence.

For example:

- Meeting 01
- Meeting 02
- Meeting 03

Meeting numbers are allocated when meeting audio is submitted, providing a consistent chronological record of customer consultations.

### 6. Dual PDF Report Generation

Voxara generates two professionally formatted PDF documents from the same structured AI analysis.

| Agent Intelligence Report | Customer Consultation Summary |
|---|---|
| Internal advisor documentation | Customer-facing documentation |
| Detailed conversation insights | Consultation highlights |
| Customer requirements and preferences | Relevant customer requirements |
| Buying intent and objections | Important discussion points |
| Recommended next steps | Follow-up information |

Additional capabilities include Unicode-compatible PDF generation and Tamil language font support.

### 7. Customer and Meeting Management

- Maintain individual customer profiles.
- Associate consultations with specific customers.
- Track customer-wise meeting history.
- Retrieve previously generated reports.
- Search and filter meeting records.
- Track follow-up requirements and customer intent.

### 8. Follow-Up Intelligence

Based on meeting analysis, Voxara generates actionable follow-up information.

- Suggested next steps for the advisor.
- Customer-specific follow-up recommendations.
- WhatsApp-ready follow-up message drafts.
- Important discussion points to revisit.

The advisor remains responsible for reviewing and sending customer communications.

### 9. Secure API Configuration

Advisors can configure their own AI provider credentials.

- Per-advisor API key configuration.
- Server-side credential encryption using Fernet.
- Account-specific credential association.
- Connection testing through the application.
- No requirement to hardcode provider keys in the frontend.

### 10. Responsive Interface and Appearance

- Dark and light theme support.
- Responsive dashboard and meeting interfaces.
- Advisor profile configuration.
- Centralized API settings.
- Simplified navigation for everyday advisor workflows.

---

## Application Workflow

Voxara follows a structured pipeline that transforms a customer conversation into actionable insurance sales intelligence.

```mermaid
flowchart TD
    A["Advisor selects or creates a customer"] --> B["Meeting Setup"]
    B --> C["Customer Recording Consent"]
    C --> D["Record Audio or Upload Recording"]
    D --> E["Sarvam AI - Speech-to-Text"]
    E --> F["Multilingual Transcript"]
    F --> G["Google Gemini - Conversation Analysis"]
    H["Structured Insurance Product Database"] --> G
    G --> I["Structured Customer Intelligence"]
    I --> J["Meeting Summary and Follow-up Suggestions"]
    I --> K["Agent Intelligence Report"]
    I --> L["Customer Consultation Summary"]
    J --> M["Customer Meeting History"]
    K --> M
    L --> M
```

### Workflow Stages

| Stage | Component | Responsibility |
|---|---|---|
| 1 | Customer Management | Selects or creates the customer profile |
| 2 | Meeting Setup | Configures meeting details and language |
| 3 | Consent Verification | Confirms customer permission for recording |
| 4 | Audio Capture | Records or uploads the consultation |
| 5 | Sarvam AI | Converts audio into text |
| 6 | Google Gemini | Extracts structured customer intelligence |
| 7 | Product Intelligence | Supplies structured insurance product information |
| 8 | Report Generation | Creates agent and customer PDF reports |
| 9 | Follow-Up Intelligence | Produces suggested actions and message drafts |
| 10 | Meeting History | Maintains customer-wise consultation records |

---

## System Architecture

Voxara is organized into two independently deployable services: a Next.js frontend and a FastAPI backend.

```mermaid
flowchart TB
    subgraph FRONTEND["Frontend - Next.js"]
        A["Advisor Dashboard"]
        B["Customer Management"]
        C["Meeting Recording"]
        D["Product Intelligence"]
        E["Reports and Settings"]
    end

    subgraph BACKEND["Backend - FastAPI"]
        F["REST API"]
        G["Authentication and Authorization"]
        H["Meeting Processing"]
        I["AI Provider Integration"]
        J["Product Intelligence Service"]
        K["PDF Generation"]
        L["Database and Storage"]
    end

    subgraph AI["External AI Services"]
        M["Sarvam AI - Saaras v4"]
        N["Google Gemini"]
    end

    A --> F
    B --> F
    C --> F
    D --> F
    E --> F

    F --> G
    G --> H
    H --> I
    I --> M
    I --> N
    H --> J
    J --> L
    H --> K
    K --> L
    H --> L
```

### Frontend

The frontend provides the advisor-facing application, including:

- Dashboard and activity overview.
- Customer profile management.
- Meeting creation and audio recording.
- Product information interface.
- Reports and meeting history.
- API key and advisor profile settings.

### Backend

The backend handles the core application logic:

- Authentication and advisor-specific data access.
- Audio processing and transcription orchestration.
- AI provider communication.
- Structured conversation analysis.
- Insurance product information management.
- PDF report generation.
- API credential encryption.
- Database operations and file storage.

### AI Processing

| Provider | Model / Service | Purpose |
|---|---|---|
| Sarvam AI | Saaras v4 | Speech-to-text transcription |
| Google Gemini | `gemini-3.5-flash-lite` | Structured conversation intelligence |

---

## Technology Stack

### Frontend

| Technology | Purpose |
|---|---|
| Next.js 15 | React application framework |
| React 19 | User interface |
| TypeScript | Type-safe application development |
| Tailwind CSS | Styling and responsive layouts |
| Lucide Icons | Interface icons |

### Backend

| Technology | Purpose |
|---|---|
| Python 3.12 | Backend development |
| FastAPI | REST API framework |
| Uvicorn | ASGI server |
| Pydantic | Data validation |
| ReportLab | PDF generation |
| Cryptography (Fernet) | API credential encryption |
| PyMuPDF | PDF processing |
| pdfplumber | PDF text extraction |
| pypdf | PDF document processing |

### AI and Intelligence

| Technology | Purpose |
|---|---|
| Sarvam AI Saaras v4 | Multilingual speech recognition |
| Google Gemini | Conversation analysis and structured extraction |

### Database and Infrastructure

| Technology | Purpose |
|---|---|
| SQLite | Local database option |
| Supabase PostgreSQL | Cloud database option |
| Supabase Storage | Cloud storage integration |
| Docker | Containerization |
| Docker Compose | Multi-service orchestration |
| Vercel | Frontend deployment |
| Render | Backend deployment |

---

## Repository Structure

```text
Voxara/
│
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── schemas/
│   │   └── repositories/
│   │
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── lib/
│   │   └── types/
│   │
│   ├── public/
│   ├── Dockerfile
│   ├── package.json
│   └── .env.example
│
├── data/
│   ├── artifacts/
│   │   ├── ApiKeys.png
│   │   ├── Homepage.png
│   │   ├── Recording.png
│   │   └── Voxara Voice Intelligence Banner (1).png
│   │
│   ├── product_pdfs/
│   └── seed_products.json
│
├── supabase/
│   └── migrations/
│
├── .dockerignore
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

---

## Getting Started

### Prerequisites

- Git
- Docker Desktop or Docker Engine
- Docker Compose

For development without Docker:

- Python 3.12
- Node.js 20+
- npm

### 1. Clone the Repository

```bash
git clone https://github.com/RagulRishwanth/Voxara.git
cd Voxara
```

### 2. Run with Docker Compose

Build and launch the application:

```bash
docker compose up --build
```

| Service | Local URL |
|---|---|
| Voxara Web Application | http://localhost:3000 |
| FastAPI Backend | http://localhost:8000 |
| Swagger API Documentation | http://localhost:8000/docs |
| Backend Health Check | http://localhost:8000/api/health |

Stop the services:

```bash
docker compose down
```

### 3. Local Development Without Docker

#### Backend Setup

From the repository root:

```bash
python -m venv venv
```

Activate the environment.

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r backend/requirements.txt
```

Start the backend:

```bash
uvicorn app.main:app --app-dir backend --reload --host 0.0.0.0 --port 8000
```

Backend URL:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

#### Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
```

Configure the backend URL in the frontend environment:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

---

## API Configuration

Voxara allows advisors to configure their AI provider credentials directly through the application.

Navigate to:

**Settings & API Keys → API Configuration**

### Sarvam AI

Sarvam AI is responsible for converting customer meeting audio into text.

1. Create an API subscription through Sarvam AI.
2. Obtain the API key.
3. Open Voxara Settings.
4. Enter the Sarvam AI API key.
5. Save the key.
6. Use Test Connection to verify the configuration.

Website: https://www.sarvam.ai/

### Google Gemini

Google Gemini processes the transcript and generates structured conversation intelligence.

1. Open Google AI Studio.
2. Generate a Gemini API key.
3. Open Voxara Settings.
4. Enter the Gemini API key.
5. Save the key.
6. Use Test Connection to verify the configuration.

Website: https://aistudio.google.com/

### Credential Security

- API keys are submitted to the backend.
- Credentials are encrypted server-side using Fernet.
- Stored credentials are associated with the respective advisor account.
- Real API keys must never be committed to source control.

---

## Deployment

Voxara supports independent deployment of its frontend and backend.

### Frontend - Vercel

The frontend is deployed using Vercel.

**Live Application:** https://voxara-sigma.vercel.app/

Typical deployment configuration:

| Setting | Value |
|---|---|
| Framework | Next.js |
| Root Directory | `frontend` |
| Deployment Platform | Vercel |

Configure the backend API URL using the appropriate environment variable:

```env
NEXT_PUBLIC_API_BASE_URL=https://your-backend-domain.example.com
```

### Backend - Render

The backend is containerized using Docker and deployed independently.

Typical deployment configuration:

| Setting | Value |
|---|---|
| Runtime | Docker |
| Root Directory | Repository root |
| Dockerfile Path | `backend/Dockerfile` |
| Health Check Path | `/api/health` |
| Service Port | Runtime-provided port |

The backend requires the appropriate production environment variables, including:

- `APP_ENV`
- `FRONTEND_URL`
- `API_KEY_ENCRYPTION_SECRET`
- Database configuration, where applicable.
- Supabase configuration, when using Supabase services.

Production deployments should use persistent database and file storage rather than relying on temporary container filesystem storage.

---

## Database and Storage

Voxara supports local development and cloud-oriented storage configurations.

### Local Development

- SQLite provides a lightweight relational database option.
- Docker Compose can use persistent volumes for configured application data.
- Product information is maintained through structured database records.

### Cloud Configuration

Supabase integration provides:

- PostgreSQL database connectivity.
- Cloud storage capabilities.
- Database migrations.
- A foundation for persistent application data.

### Insurance Product Data

Official insurer product brochures are maintained under:

```text
data/product_pdfs/
```

These documents provide the source material for structured insurance product information.

The product intelligence workflow extracts information from these documents and makes the resulting records available to the application.

---

## Security and Privacy

Voxara is designed around advisor-specific data access and consent-based meeting capture.

Key considerations:

- Explicit customer consent is required before recording a consultation.
- AI processing is initiated as part of the advisor's meeting workflow.
- API credentials are encrypted server-side.
- Customer and meeting records are associated with advisor accounts.
- Production deployments should use HTTPS.
- Secrets must be configured through environment variables or secure deployment settings.

Insurance consultations may contain personal, financial, and medical information. Advisors should obtain appropriate consent and handle customer information in accordance with applicable privacy requirements and organizational policies.

---

## Limitations and Dependencies

Voxara relies on external AI providers for its core speech recognition and conversation intelligence capabilities.

| Dependency | Impact |
|---|---|
| Sarvam AI | Required for the configured speech transcription workflow |
| Google Gemini | Required for the configured conversation analysis workflow |
| Database service | Required for persistent customer and meeting records |
| Storage service | Required for persistent audio and generated report storage |

Additional considerations:

- AI provider availability and API limits can affect processing time.
- Transcription quality depends on audio clarity, background noise, accents, and code-mixing.
- AI-generated insights and product-related recommendations should be reviewed by the advisor.
- Product information depends on the accuracy and completeness of imported insurer documentation.
- API usage may incur costs based on audio duration, transcription requests, and LLM token consumption.
- Production deployments require appropriate persistent storage and security configuration.

Voxara is an AI-assisted sales intelligence tool. It does not replace professional insurance advice, insurer policy documentation, underwriting decisions, or regulatory compliance processes.

---

## Future Enhancements

Potential areas for further development include:

- Expanded support for Indian regional languages.
- Advanced customer engagement and follow-up tracking.
- Automated follow-up reminders and calendar integration.
- Enhanced product comparison and recommendation workflows.
- Advanced analytics for advisor performance and conversion trends.
- Team-level dashboards for insurance agencies.
- Deeper integration with insurance CRM platforms.
- Additional AI provider integrations.
- Enhanced reporting and business intelligence capabilities.

---

## Hackathon Project

Voxara demonstrates how speech recognition, large language models, structured product intelligence, and document automation can be combined to address a practical workflow challenge in the insurance industry.

The project focuses on reducing manual administrative work for insurance advisors while improving the consistency and usefulness of customer consultation records.

The platform brings together:

- Multilingual voice transcription.
- AI-powered conversation intelligence.
- Structured insurance product information.
- Customer and meeting management.
- Automated report generation.
- Secure advisor-level API configuration.

**The objective is simple: turn insurance conversations into structured intelligence and actionable next steps.**

---

## Contributors

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/RagulRishwanth">
        <img src="https://github.com/RagulRishwanth.png" width="100px;" alt="Ragul Rishwanth"/>
        <br />
        <sub><b>Ragul Rishwanth P</b></sub>
      </a>
      <br />
      Project Developer
    </td>
    <td align="center">
      <a href="https://github.com/Poorni-DataScientist">
        <img src="https://github.com/Poorni-DataScientist.png" width="100px;" alt="Poorni"/>
        <br />
        <sub><b>Poornima G</b></sub>
      </a>
      <br />
      Project Developer
    </td>
  </tr>
</table>

---
<p align="center">
  <br />
  <strong>Voxara — Intelligence Behind Voice</strong>
  <br />
  Turning conversations into intelligence.
</p>

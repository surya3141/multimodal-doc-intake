# Multimodal Document Intake

Advanced document processing system that extracts structured information from PDFs and scanned documents with confidence scoring and human-in-the-loop review.

---

## Features

- **PDF & Scan Ingestion** – Parse digital PDFs with `pypdf`; OCR scanned pages with `pytesseract` + `PyMuPDF`
- **Multimodal Extraction** – GPT-4o extracts structured fields and tables with bounding box locations
- **Confidence Scoring** – Per-field confidence with configurable threshold for auto-approval
- **Human Review UI** – Next.js dashboard for reviewing, correcting, and approving low-confidence extractions
- **Table Preservation** – Extracted tables maintain headers and row structure
- **Batch Processing** – Queue multiple documents with priority-based scheduling
- **Analytics Dashboard** – Track extraction accuracy, throughput, and field-level metrics
- **S3 Storage** – Documents stored in AWS S3 (MinIO for local dev)
- **PostgreSQL Metadata** – Full audit trail with processing events

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌──────────────┐
│  Frontend    │───>│  FastAPI     │───>│  PostgreSQL   │
│  (Next.js)  │    │  Backend     │    │  (metadata)   │
└─────────────┘    └──────┬──────┘    └──────────────┘
                          │
                   ┌──────┴──────┐
                   │   Celery    │───> S3 / MinIO
                   │   Worker    │     (documents)
                   └──────┬──────┘
                          │
                   ┌──────┴──────┐
                   │   Redis     │
                   │  (broker)   │
                   └─────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Task Queue | Celery + Redis |
| Database | PostgreSQL 15 + Alembic |
| Storage | AWS S3 / MinIO |
| PDF Parsing | pypdf, PyMuPDF |
| OCR | pytesseract + Pillow |
| Extraction | OpenAI GPT-4o (multimodal) |
| Frontend | Next.js 14, TailwindCSS, TypeScript |
| Deployment | Docker Compose |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- (Optional) OpenAI API key for real extraction

### 1. Clone & Configure

```bash
cd multimodal-doc-intake
cp .env.example .env
# Edit .env with your settings (especially OPENAI_API_KEY)
```

### 2. Start with Docker Compose

**Development (with hot reload):**
```bash
docker compose -f docker-compose.dev.yml up --build
```

**Production:**
```bash
docker compose up --build -d
```

### 3. Access the Application

| Service | URL |
|---------|-----|
| Frontend (Review UI) | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| API Docs (Redoc) | http://localhost:8000/redoc |
| MinIO Console | http://localhost:9001 |

### 4. Run Database Migrations

```bash
docker compose exec backend alembic upgrade head
```

## API Endpoints

### Documents

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/documents/upload` | Upload a PDF or scanned image |
| `GET` | `/api/v1/documents/` | List documents (paginated, filterable) |
| `GET` | `/api/v1/documents/{id}` | Get document with extraction results |
| `GET` | `/api/v1/documents/{id}/download` | Get presigned download URL |
| `POST` | `/api/v1/documents/{id}/reprocess` | Re-trigger extraction |
| `DELETE` | `/api/v1/documents/{id}` | Delete document |

### Review

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/review/` | List review tasks |
| `GET` | `/api/v1/review/queue` | Get pending review queue |
| `GET` | `/api/v1/review/{id}` | Get review task detail |
| `PUT` | `/api/v1/review/{id}/decide` | Submit review decision |
| `POST` | `/api/v1/review/{id}/comments` | Add review comment |

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/analytics/summary` | Comprehensive analytics |
| `GET` | `/api/v1/analytics/extraction-accuracy` | Per-field accuracy |

### Auth

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/auth/register` | Register user |
| `POST` | `/api/v1/auth/login` | Login (JWT) |
| `GET` | `/api/v1/auth/me` | Current user profile |

## Usage Examples

### Upload a Document

```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "file=@invoice.pdf" \
  -F "priority=high" \
  -F "tags=invoice,Q1"
```

### List Documents

```bash
curl http://localhost:8000/api/v1/documents/?status=review_required&page=1&page_size=10
```

### Submit Review Decision

```bash
curl -X PUT http://localhost:8000/api/v1/review/{review_id}/decide \
  -H "Content-Type: application/json" \
  -d '{
    "decision": "corrected",
    "corrections": {"total_amount": "1,250.00"},
    "comment": "Fixed total amount"
  }'
```

### Get Analytics

```bash
curl http://localhost:8000/api/v1/analytics/summary?days=30
```

## Processing Pipeline

1. **Upload** → Document stored in S3, metadata in PostgreSQL
2. **Ingestion** → PDF parsed or OCR applied to scanned pages
3. **Extraction** → GPT-4o extracts structured fields + tables
4. **Confidence** → Per-field scores evaluated against threshold (default: 85%)
5. **Routing** → High-confidence → auto-approved; Low-confidence → review queue
6. **Review** → Human approves, corrects, or rejects via dashboard
7. **Completion** → Extraction results finalized with audit trail

## Development

### Run Backend Locally

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Run Celery Worker

```bash
cd backend
celery -A app.celery_app worker --loglevel=debug --queues=processing,batch
```

### Run Frontend Locally

```bash
cd frontend
npm install
npm run dev
```

### Run Tests

```bash
cd backend
pytest tests/ -v
```

## Project Structure

```
multimodal-doc-intake/
├── docker-compose.yml          # Production orchestration
├── docker-compose.dev.yml      # Development with hot reload
├── .env.example                # Environment template
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/                # Database migrations
│   ├── app/
│   │   ├── main.py             # FastAPI application
│   │   ├── config.py           # Settings (pydantic-settings)
│   │   ├── database.py         # SQLAlchemy async engine
│   │   ├── api/
│   │   │   ├── documents.py    # Upload, list, download
│   │   │   ├── review.py       # Review queue & decisions
│   │   │   ├── analytics.py    # Metrics & dashboards
│   │   │   └── auth.py         # JWT authentication
│   │   ├── models/
│   │   │   └── models.py       # SQLAlchemy ORM models
│   │   ├── schemas/
│   │   │   └── schemas.py      # Pydantic request/response
│   │   ├── services/
│   │   │   ├── ingestion.py    # PDF/OCR pipeline
│   │   │   ├── extraction.py   # Multimodal model extraction
│   │   │   ├── storage.py      # S3 upload/download
│   │   │   ├── confidence.py   # Scoring & review routing
│   │   │   └── notifications.py # Redis pub/sub notifications
│   │   └── celery_app/
│   │       ├── __init__.py     # Celery configuration
│   │       └── tasks.py        # Async processing pipeline
│   └── tests/
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   └── src/
│       ├── app/
│       │   ├── page.tsx        # Dashboard
│       │   ├── upload/         # Upload page
│       │   ├── documents/      # Document list
│       │   ├── review/         # Review queue & panel
│       │   └── analytics/      # Analytics dashboard
│       ├── components/
│       │   ├── Sidebar.tsx
│       │   ├── DocumentCard.tsx
│       │   ├── UploadZone.tsx
│       │   ├── ReviewPanel.tsx
│       │   ├── ConfidenceBadge.tsx
│       │   └── StatusBadge.tsx
│       └── lib/
│           ├── api.ts          # API client
│           └── types.ts        # TypeScript types
```

## License

MIT

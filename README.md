# LifeOS

A personal operating system for daily discipline, career tracking and social media publishing, built as a full-stack web app.

**Stack:** Flask · PostgreSQL · React (Vite) · JWT auth · Official YouTube & Meta (Instagram / Facebook) APIs

---

## Modules

### Discipline

Daily habit tracking for gym, job, study and project work.

- Daily score, notes and one-click habit toggles
- Month calendar, month matrix and year heatmap
- Streaks and yearly analytics

### Career

Job application tracker.

- Application records with status, dates, portal, salary range and skills
- Activity timeline for every application
- Stats overview and CSV export

### Social Media Hub

Upload a video once and publish it to several platforms through their official APIs.

- **YouTube:** Google OAuth 2.0, resumable chunked uploads, processing status polling, retry from the last confirmed byte
- **Instagram Reels:** Meta OAuth, direct (resumable) upload, so it works on plain `localhost` with no tunnel
- **Facebook Pages:** video publishing with Page access tokens
- Several accounts per platform; choose the account per post
- Idempotent publishing: already-published posts are never posted twice, failed ones can be retried
- OAuth tokens encrypted at rest (Fernet); no passwords requested or stored
- Post history and dashboard

### Admin

- User management (create, activate/deactivate)
- Per-user module permissions

### Portfolio

A public portfolio page served by the same frontend.

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 14+

### 1. Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
npm run install:all
```

### 2. Create the databases

```bash
createdb lifeos
createdb lifeos_test   # used by the test suite
```

Tables are created automatically when the backend starts.

### 3. Configure environment

```bash
cp .env.example backend/.env
```

Fill in `backend/.env` with your database credentials and secrets. Generate an encryption key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

`backend/.env` is git-ignored. Never commit it.

### 4. Run

```bash
npm run dev
```

- Frontend: <http://localhost:5173>
- Backend API: <http://localhost:5000>

Alternatives: `./run.sh` or `make dev`.

---

## Scripts

| Command | What it does |
| --- | --- |
| `npm run dev` | Start backend and frontend together |
| `npm run backend` | Start only the Flask API |
| `npm run frontend` | Start only the React app |
| `npm run build:frontend` | Production build of the frontend |
| `npm run test:backend` | Run the backend test suite (pytest) |

---

## Testing

The backend has a pytest suite covering authentication, module permissions, the upload pipeline, OAuth flows and publishing for YouTube, Instagram and Facebook. External APIs are mocked, and tests run against the separate `lifeos_test` database.

```bash
source venv/bin/activate
pytest
```

---

## Project Structure

```text
LIFEOS/
├── backend/
│   ├── app.py            # Flask app and blueprint registration
│   ├── config.py         # Environment-driven configuration
│   ├── database/         # Connection and schema setup
│   ├── routes/           # API endpoints per module
│   ├── services/         # OAuth, upload and publishing logic
│   ├── utils/            # JWT, encryption, auth decorators
│   └── tests/            # pytest suite
├── frontend/
│   └── src/
│       ├── pages/        # Discipline, Career, Social Media, Admin
│       ├── components/   # Layouts, navigation, shared UI
│       ├── services/     # API clients
│       └── portfolio/    # Portfolio page
├── docs/                 # Platform setup guides
├── .env.example          # Environment template
└── package.json          # Scripts to run both apps
```

---

## Platform Setup Guides

- [YouTube OAuth setup](docs/YOUTUBE_OAUTH_SETUP.md)
- [YouTube publishing guide](docs/YOUTUBE_PUBLISHING_GUIDE.md)
- [Instagram & Meta setup](docs/INSTAGRAM_SETUP_GUIDE.md)

---

## Roadmap

- **Content Studio:** AI-assisted short videos on mythology (script, voice-over, visuals, render), reviewed and approved in LifeOS before publishing through the Social Media Hub
- Social analytics dashboard

## hello
## helsdnfosndoif
## sdbfkbks
## shdfohseodfh
## skjdbfisdfu
## ankjfbaf
## vjgiuhlinlk
## duefcbejbdfb
## fgjjtb
## sdnfonf
## njifenwif
## yfuvuhji
## fufytgou
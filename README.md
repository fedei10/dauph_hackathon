<div align="center">
  <img src="frontend/public/assets/mascots/fahm/hello.svg" alt="Fahm's waving fennec mascot" width="190" />

  <h1>Fahm · فهم</h1>

  <p><strong>A voice for every child, in our own Derja.</strong></p>
  <p dir="rtl" lang="aeb">صوت لكلّ صغير، بالدارجة متاعنا</p>
  <p>Offline-first augmentative and alternative communication (AAC) for Tunisian children.</p>

  <p>
    <a href="https://github.com/fedei10/fahm"><img alt="GitHub stars" src="https://img.shields.io/github/stars/fedei10/fahm?style=flat-square&amp;color=E5A11A" /></a>
    <a href="https://github.com/fedei10/fahm/issues"><img alt="GitHub issues" src="https://img.shields.io/github/issues/fedei10/fahm?style=flat-square" /></a>
    <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-000000?style=flat-square&amp;logo=nextdotjs" />
    <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white" />
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&amp;logo=fastapi&amp;logoColor=white" />
    <img alt="LangGraph" src="https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&amp;logo=langgraph&amp;logoColor=white" />
  </p>

  <p>
    <a href="#why-fahm">About</a> ·
    <a href="#features">Features</a> ·
    <a href="#quick-start">Quick start</a> ·
    <a href="#architecture">Architecture</a> ·
    <a href="#documentation">Docs</a> ·
    <a href="#contributing">Contributing</a>
  </p>
</div>

---

## Why Fahm?

A child may know exactly what they want to say without being able to say it. Communication tools should meet that child where they are — including in the language they hear at home.

**Fahm** (فهم, understanding) is a picture-based communication app for children who speak little or not at all. It lets children tap familiar pictures, build sentences and hear them spoken in Tunisian Arabic (Derja). The app is designed for phones and tablets, with a right-to-left interface and a core experience that can work without an internet connection.

Parents and caregivers can adapt the experience to their child's needs, set communication goals and review personalized activities before making them available to the child.

> Fahm is a communication aid, not a diagnostic tool or a replacement for a speech-language therapist. It has not yet been clinically validated.

## Features

<div align="center">
  <img src="frontend/public/assets/pictograms/colour/water.svg" width="68" alt="Water" />
  <img src="frontend/public/assets/pictograms/colour/apple.svg" width="68" alt="Apple" />
  <img src="frontend/public/assets/pictograms/colour/ball.svg" width="68" alt="Ball" />
  <img src="frontend/public/assets/pictograms/colour/book.svg" width="68" alt="Book" />
  <p><em>A glimpse of Fahm's built-in pictogram library.</em></p>
</div>

| | Feature | What it does |
| :---: | --- | --- |
| 💬 | **Talking board — نحكي** | 158 built-in Derja words, fixed tile positions, sentence building and spoken output. |
| 📅 | **Daily routines — نهاري** | Visual morning and evening schedules that show what happens now and next. |
| 🧩 | **Play — نلعب** | Gentle picture-matching activities with supportive feedback and no losing state. |
| 📖 | **Stories — حكاياتي** | Short, narrated stories about familiar everyday situations. |
| 🖼️ | **Personal photos — تصاوري** | Create communication scenes using familiar photos and place words on objects. |
| 📷 | **Show me — ورّيني** | Optional on-device object recognition with spoken labels. |
| ✨ | **AI personalization** | Draft vocabulary, stories, exercises and routines around a caregiver's goal. |
| 👪 | **Caregiver space** | PIN-protected controls for preferences, boards, goals and communication summaries. |
| 📱 | **Offline-first PWA** | Use the core child experience offline after initial setup and caching. |

The child-facing app is in Derja; the landing page is also available in French and English. Built-in speech audio is bundled with the app, while AI plans and newly generated audio require the backend.

## AI that assists, not decides

Fahm uses LangGraph to prepare structured, personalized communication activities. The AI does not publish directly to the child's board.

```mermaid
flowchart LR
    A["Caregiver sets a goal"] --> B["AI drafts a plan"]
    B --> C["Deterministic checks"]
    C --> D{"Caregiver review"}
    D -->|Approve| E["Publish to child's experience"]
    D -->|Revise| B
    D -->|Reject| F["Discard draft"]
```

For example, a caregiver might write **"Help my child ask for water."** Fahm can propose relevant vocabulary, a short story and a matching activity. The caregiver can accept, revise or reject the draft.

The engine supports persistent workflow state, grounded vocabulary retrieval, configurable model routing and opt-in preference memory. Read the [AI engine guide](docs/AI_ENGINE.md) and [memory documentation](docs/MEMORY.md) for details.

## Quick start

The fastest way to explore Fahm is to run the frontend. The backend is optional for the basic local experience.

### 1. Clone the repository

```bash
git clone https://github.com/fedei10/fahm.git
cd fahm
```

### 2. Run the frontend

**Prerequisites:** Node.js 22 LTS (recommended), npm, and a Clerk application for authentication configuration.

```bash
cd frontend
npm ci
cp .env.example .env.local
```

Set the following in `frontend/.env.local` using your own Clerk keys:

```dotenv
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
CLERK_SECRET_KEY=
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

```bash
npm run dev
```

Open [localhost:3000](http://localhost:3000). Choose the try-now option (نجرّب توّا) to explore the child experience without signing into an account.

To test the production service worker and offline caching, stop the development server and run:

```bash
npm run build
npm start
```

> [!NOTE]
> The frontend downloads an optional vision model before development and production builds. The camera activity has a smaller fallback model. Camera access requires HTTPS or localhost.

### 3. Run the backend (optional)

**Prerequisites:** Python 3.12+, [uv](https://docs.astral.sh/uv/), PostgreSQL and Make. Use Docker if you want a disposable local database.

From the repository root:

```bash
cd backend
cp .env.example .env
make install
```

Configure `backend/.env` before running migrations:

| Configuration | Purpose |
| --- | --- |
| `POSTGRES_*` | PostgreSQL connection settings; use a direct or session connection with schema creation privileges. |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY` | Clerk authentication. |
| `LLM_PROVIDER`, `GROQ_API_KEY` | AI inference; see the AI engine guide for alternative routing. |
| `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` | On-demand speech synthesis. |
| `LANGSMITH_API_KEY` | Optional workflow tracing. |

```bash
make migrate
make run
```

The API is available at [localhost:8000](http://localhost:8000), with interactive documentation at [localhost:8000/docs](http://localhost:8000/docs).

See [local backend setup](docs/API.md#running-locally) and the [synthetic demo walkthrough](docs/AI_ENGINE.md#demo) for database creation, seed data and provider setup. The example files contain additional configuration options. Never commit real credentials.

## Architecture

```mermaid
flowchart TD
    U["Child / Caregiver"] --> W["Next.js · PWA"]
    W --> L["Local storage · Service worker"]
    W --> V["On-device vision · Bundled audio"]
    W <-->|"Authenticated API"| B["FastAPI"]
    W -.-> C["Clerk"]
    B --> P[("PostgreSQL")]
    B --> G["LangGraph"]
    G --> P
    G --> M["Configured LLM provider"]
    B --> S["Azure Speech"]
    B -.-> O["OpenTelemetry · Grafana"]
    G -.-> T["LangSmith"]
```

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js 16, React, TypeScript, Tailwind CSS |
| Backend | FastAPI, Python, SQLAlchemy, Alembic |
| Persistence | PostgreSQL, local browser storage, LangGraph checkpoints |
| AI | LangGraph, LangChain, Groq / FreeLLMAPI routing, LangMem |
| Speech & vision | Azure Speech, MediaPipe, ONNX Runtime Web |
| Authentication | Clerk |
| Observability | OpenTelemetry, Grafana LGTM, LangSmith |

### Repository structure

```text
fahm/
├── frontend/
│   ├── app/                 # Landing, setup, child and caregiver routes
│   ├── components/          # UI, games, mascot and communication components
│   ├── lib/                 # Local state, vocabulary, speech and API integration
│   └── public/              # Pictograms, mascot, audio and offline assets
├── backend/
│   ├── app/                 # API, services, models and AI workflows
│   ├── alembic/             # Database migrations
│   ├── scripts/             # Seed, catalog and provider utilities
│   ├── tests/               # Backend and personalization tests
│   └── Grafana/             # Local observability stack
├── docs/                    # API, AI engine and memory documentation
├── qa-feedback/             # Application QA reports
└── qa-website/              # Landing-page QA reports
```

## Privacy and accessibility

Fahm is designed around the child's autonomy and the caregiver's control.

- Health answers, allergies, personal photos and the caregiver PIN remain on the device.
- Camera recognition is opt-in and processed on-device; camera frames are not stored or uploaded.
- With an account, selected profile fields, communication events and goals are sent to the backend. Configured inference providers may process personalization context, and Azure receives text for new speech audio.
- AI-generated content requires caregiver approval before publication.
- Words retain their positions on the board, and the interface does not rely on color alone to communicate meaning.
- Fahm does not record a child's voice or attempt to infer emotions from their face.

Use synthetic profiles for development and live provider tests. Pictograms and Derja vocabulary still need review with speech-language professionals and native speakers.

## Development

Run `make quality` from the repository root for the synthetic regression suite.
See [Quality engineering](docs/QUALITY.md) for prerequisites, failure artifacts and live checks.

Run these commands from the corresponding directory:

| Task | Command |
| --- | --- |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend production build | `cd frontend && npm run build` |
| Backend lint | `cd backend && make lint` |
| Start isolated test database | `cd backend && make test-db` |
| Run backend tests | `cd backend && make test` |
| Start local telemetry stack | `cd backend/Grafana && docker compose up -d` |

The backend test suite resets its dedicated local test database. Live AI tests require provider credentials and can consume quota.

## Documentation

| Guide | Description |
| --- | --- |
| [Frontend](frontend/README.md) | Local setup, offline support and frontend conventions |
| [API reference](docs/API.md) | API contracts, authentication and backend setup |
| [AI engine](docs/AI_ENGINE.md) | Personalization workflows, model routing and demos |
| [Memory](docs/MEMORY.md) | Reviewed preferences and controlled experiments |
| [Gateway catalog](docs/GATEWAY_CATALOG.md) | Recorded inference-provider discovery results |
| [Design assets](frontend/public/assets/README.md) | Pictograms, palettes and mascot assets |

## Contributing

Contributions and feedback are welcome, especially from Tunisian Arabic speakers, accessibility specialists, speech-language professionals and developers.

1. Open an [issue](https://github.com/fedei10/fahm/issues) to discuss a bug, improvement or idea.
2. Fork the repository and create a feature branch.
3. Make your changes and run the relevant lint checks and tests.
4. Submit a [pull request](https://github.com/fedei10/fahm/pulls) explaining what changed and how to verify it.

When modifying the child experience, preserve stable word positions, accessible interactions and the privacy boundaries documented in the frontend and API guides. Use only synthetic data in bug reports and screenshots.

## License

A repository-wide license has not yet been specified. Please check with the maintainers before redistributing code or artwork.

---

<div align="center">
  <img src="frontend/public/assets/mascots/fahm/love.svg" width="85" alt="Fahm's fennec mascot with a heart" />
  <p><strong>Every child deserves to be heard.</strong></p>
  <p>Built for Tunisia, in the language children hear at home.</p>
  <p><a href="https://github.com/fedei10/fahm">Star Fahm on GitHub</a> if you believe in more accessible communication.</p>
</div>

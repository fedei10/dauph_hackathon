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
    <img alt="Python 3.12 to 3.14" src="https://img.shields.io/badge/Python-3.12--3.14-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white" />
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&amp;logo=fastapi&amp;logoColor=white" />
    <img alt="LangGraph" src="https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&amp;logo=langgraph&amp;logoColor=white" />
  </p>

  <p>
    <a href="#why-fahm">About</a> ·
    <a href="#what-it-does">Features</a> ·
    <a href="#run-it">Run it</a> ·
    <a href="#how-it-fits-together">Architecture</a> ·
    <a href="#more-documentation">Docs</a> ·
    <a href="#contributing">Contributing</a>
  </p>
</div>

---

The child touches pictures, and Fahm says the words out loud in Derja. Around the board there are daily routines, stories, games and a space for parents, including lesson plans prepared by AI that an adult must approve before the child sees them.

![Fahm's screens: home, talking board, game, daily routine and parents' space](docs/images/screens.jpg)

<div align="center">
  <video src="docs/images/fahm-live-coach-demo.mp4" controls width="280" title="Fahm live coach demo"></video>
  <p><sub>Demo: a live coach round — Fahm models the word, the child answers, Fahm responds.</sub></p>
</div>

## Contents

- [Why Fahm](#why-fahm)
- [What it does](#what-it-does)
- [Screenshots](#screenshots)
- [Tech stack](#tech-stack)
- [How it fits together](#how-it-fits-together)
- [Run it](#run-it)
- [Settings](#settings)
- [Tests and checks](#tests-and-checks)
- [Project structure](#project-structure)
- [Voice, pictures and camera](#voice-pictures-and-camera)
- [Privacy and safety](#privacy-and-safety)
- [Known limits](#known-limits)
- [Problems and fixes](#problems-and-fixes)
- [More documentation](#more-documentation)
- [Contributing](#contributing)
- [License](#license)

## Why Fahm

Some children understand far more than they can say. Picture boards (augmentative and alternative communication, or AAC) give them another way to speak, but a board only helps if it speaks the language of the home. Fahm is built for Tunisian families from the start: the words, the voice, the food, the places and the celebrations are Tunisian.

Three ideas guide the design:

- **Words never move.** Children remember where a word is with their hands, so a word always keeps its place. Hiding one leaves its place empty.
- **It works without internet.** A child's voice cannot depend on the connection.
- **Adults decide.** AI prepares, a parent or caregiver approves.

## What it does

### For the child

| Screen | What happens there |
| --- | --- |
| **نحكي**, talk | Touch pictures to build a sentence, then hear it. Boards of 6, 12 or 24 pictures, on five pages: basics, food, play, feelings and my world. A sixth page holds the family's own words |
| **نهاري**, my day | Morning and evening routines, one step at a time |
| **نلعب**, play | Find the right picture among a few. There is no losing: a wrong answer brings a hint |
| **ورّيني**, show me | Find a real object at home and show it to the camera. A parent turns it on |
| **حكاياتي**, my stories | Short illustrated stories, such as asking for help, brushing teeth or going to the doctor |
| **نتعلّم نحكي**, learn to speak | Pick a word, tap **اضغط واحكي** and hear your attempt with **اسمع صوتي**. With a linked account and a connection, Fahm checks the word and models it again when needed. |
| **نحكي مع فهم**, live coach | Practise three words, one minute each. Use the microphone button for individual turns or have a caregiver enable one hands-free session. |
| **تصاوري**, my photos | Family photos with words placed on them. Appears once a parent adds a photo |

### For the parents

The parents' space is behind a PIN.

#### Starting a hands-free session

1. During [first setup](http://localhost:3000/setup), signed-in caregivers can opt in immediately after confirming their PIN. Choose **كمّل من غير الميكرو** to skip. For later sessions, open [نتعلّم نحكي](http://localhost:3000/parent/speech) in the parents’ space. The profile needs to be linked and online for checking.
2. Read the audio notice, select **نوافق على الميكرو التلقائي للحصّة هاذي**, and slide **عدّي التليفون للصغير** all the way left (keyboard users can press End). The parent area locks.
3. Hand over the device. The child taps **نبدأو بالميكرو** and allows microphone access if prompted. Fahm models the word, listens for up to five seconds, and responds before listening again. Each word has up to three attempts. The child can finish a turn early, skip a word or stop automatic listening with **سكّر الميكرو**.

This is guided turn-taking. Feedback is about hearing the target word. The coach never grades individual sounds or shows the recogniser’s transcript to the child. The handoff is for one session in this tab. It expires after three minutes if unused. Leaving the activity ends automatic listening.

#### Other caregiver tools

- **Today and weekly report**: words used, longest sentence and most used words, ready to share.
- **نتعلّم نحكي**: progress for each practised word, and the attempts the app was unsure about, so you can say whether your child said the word.
- **Goals**: describe a goal in your own words. The AI proposes words, a story and an exercise. Approve it, ask for changes or refuse it.
- **Board**: hide words, add your own, place words on photos, change the routines.
- **Settings**: child's profile, health, screen, sounds and music, camera game, PIN, account, privacy and help.

### Landing page

The public page exists in Derja (`/`), French (`/fr`) and English (`/en`), with a board to try. Families who have already set up the app go straight from `/` to the child's screen.

## Screenshots

| Welcome | Child's home | Talk board |
| --- | --- | --- |
| <img src="docs/images/screens/welcome.jpg" alt="Fahm welcome page" width="220" /> | <img src="docs/images/screens/child-home.jpg" alt="Child's home screen" width="220" /> | <img src="docs/images/screens/child-talk.jpg" alt="Talking board" width="220" /> |
| Play | Live coach | Fahm speaks |
| <img src="docs/images/screens/child-play.jpg" alt="Picture-finding game" width="220" /> | <img src="docs/images/screens/live-coach.jpg" alt="Live coach session" width="220" /> | <img src="docs/images/screens/coach-fahm-speaks.jpg" alt="Fahm speaking during a live coach round" width="220" /> |
| Speech practice | Parents' space | Weekly report |
| <img src="docs/images/screens/speech-practice.jpg" alt="Speech practice" width="220" /> | <img src="docs/images/screens/parent-space.jpg" alt="Parents' space" width="220" /> | <img src="docs/images/screens/parent-report.jpg" alt="Weekly report for parents" width="220" /> |

## Tech stack

| Part | Built with |
| --- | --- |
| **App** | Next.js 16 (App Router), React 19, TypeScript 5, Tailwind CSS 4 |
| **Offline** | Service worker, `localStorage` and IndexedDB, installable as an app |
| **Camera game** | SigLIP on ONNX Runtime Web (WebGPU), MediaPipe Tasks Vision for other phones. Both run on the device |
| **API** | Python 3.12 to 3.14, FastAPI, Pydantic, SQLAlchemy 2 (async), asyncpg, Alembic |
| **Database** | PostgreSQL 17 (Supabase or your own) |
| **AI** | LangGraph and LangChain, gpt-oss-120b and gpt-oss-20b on Groq, optional FreeLLMAPI gateway, optional LangMem memory |
| **New pictures** | FLUX.1 schnell on Cloudflare Workers AI, stored in Supabase Storage or on disk |
| **Voice** | 192 recordings of the ElevenLabs voice Yasmin shipped with the app. Azure Speech (`ar-TN`) for new texts |
| **Speech practice** | Browser microphone, `ffmpeg` on the server, Azure speech recognition (`ar-TN`), rules first, then a language model only when unsure |
| **Accounts** | Clerk |
| **Monitoring** | OpenTelemetry to Grafana, Tempo, Loki and Mimir. Optional LangSmith |
| **Tools** | npm, uv, Ruff, ESLint, pytest, Playwright, Zod, types generated from the API's OpenAPI description, Docker |

## How it fits together

```mermaid
flowchart LR
  subgraph Device["Phone or tablet"]
    UI["Fahm app<br/>Next.js, React"]
    Local[("Profile, words, photos<br/>recordings, offline files")]
    Cam["Camera game<br/>SigLIP, MediaPipe"]
    UI <--> Local
    UI <--> Cam
  end
  UI -- "signed in and online" --> API["FastAPI"]
  UI -. "accounts" .-> Clerk
  API -- "checks the session" --> Clerk
  API <--> DB[("PostgreSQL")]
  API --> Agent["LangGraph agent"]
  Agent --> LLM["Groq"]
  Agent --> Img["Cloudflare Workers AI"]
  API --> TTS["Azure Speech<br/>speaking and listening"]
```

**The app works alone.** The board, routines, stories, games, recordings and report need neither an account nor the server. With an account, the app sends what is new when it is online and receives approved lessons.

**An AI lesson, step by step:**

```mermaid
flowchart LR
  Goal["Parent writes a goal"] --> Plan["Plan"] --> Find["Find words<br/>and pictures"] --> Make["Words, story<br/>and exercise"] --> Check["Automatic checks"]
  Check -- "problem" --> Repair["Redo that step,<br/>up to 2 times"] --> Check
  Check -- "fine" --> Review{"Parent reviews"}
  Review -- "change it" --> Plan
  Review -- "refuse" --> Stop["Nothing is published"]
  Review -- "approve" --> Audio["Record the voice"] --> Publish["Child sees it"]
```

Each step is saved in PostgreSQL, so a review waiting for the parent survives a server restart. The details are in [docs/AI_ENGINE.md](docs/AI_ENGINE.md).

## Run it

### What you need

| For | You need |
| --- | --- |
| The app | Node.js 20.9 or newer, npm, and a free [Clerk](https://clerk.com) application |
| The API | Python 3.12, 3.13 or 3.14 (**not 3.15**), [uv](https://docs.astral.sh/uv/), `make`, `ffmpeg` for speech practice, and Docker or a PostgreSQL database |
| AI lessons | A [Groq](https://console.groq.com) key |
| A voice for new texts | An [Azure Speech](https://azure.microsoft.com/products/ai-services/ai-speech) key |
| New pictures | A [Cloudflare](https://developers.cloudflare.com/workers-ai/) account and Workers AI token |

```bash
git clone https://github.com/fedei10/fahm.git
cd fahm
```

### 1. The app

This is enough to try the board, games, stories and routines.

```bash
cd frontend
npm ci
cp .env.example .env.local
```

Put your two Clerk keys in `.env.local`, then:

```bash
npm run dev
```

Open <http://localhost:3000>. In the setup, «نجرّب توّا» ("try it now") skips the account.

The first start downloads the 55 MB camera model. If the download fails, the app still runs and the camera game uses its smaller model.

To try the app **offline**, use the production build. Set up a child, leave the page open for a minute while the files are saved, then cut the connection:

```bash
npm run build
npm start
```

To try it **on a phone**, serve it over `https`: phones block the camera on other addresses.

### 2. The API

The API adds accounts, AI lessons and new voices. From the root of the repository:

```bash
cd backend
uv sync --locked --python 3.13
cp .env.example .env
```

Start a local database:

```bash
docker run -d --name kelma-demo-db -e POSTGRES_USER=kelma -e POSTGRES_PASSWORD=kelma -e POSTGRES_DB=kelma_demo -p 127.0.0.1:55433:5432 postgres:17-alpine
```

Fill in `backend/.env`. For this local database:

```ini
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=55433
POSTGRES_USER=kelma
POSTGRES_PASSWORD=kelma
POSTGRES_DB=kelma_demo
POSTGRES_SSLMODE=disable
PICTOGRAM_STORAGE=local
```

Add the same Clerk keys as the app. Then create the tables and start the server:

```bash
make migrate
make run
```

- Health check: <http://localhost:8000/api/v1/health>
- Interactive API documentation: <http://localhost:8000/docs>

Keep `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` in `frontend/.env.local` and start the app again.

To add an invented child with a 24-picture board to your account, copy your user ID from the Clerk dashboard:

```bash
make seed clerk=user_xxx
```

### 3. Monitoring (optional)

```bash
docker compose -f backend/Grafana/docker-compose.yml up -d
```

Grafana opens on <http://localhost:3030> (`admin` / `admin`, for local use only). Without it, set `OTEL_ENABLED=false` in `backend/.env`.

## Settings

Real values go in `frontend/.env.local` and `backend/.env`. Git ignores both. Never commit them.

### App, `frontend/.env.local`

| Name | Needed | Use |
| --- | --- | --- |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Yes | Public Clerk key |
| `CLERK_SECRET_KEY` | Yes | Secret Clerk key, used only by the Next.js server |
| `NEXT_PUBLIC_API_URL` | For the API | Address of the API, ending in `/api/v1` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | No | Where traces and errors go |
| `APP_ENV` | No | Environment name shown in the monitoring |

### API, `backend/.env`

| Names | Needed | Use |
| --- | --- | --- |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY` | Yes | Checks who is signed in |
| `CLERK_AUTHORIZED_PARTIES`, `CORS_ORIGINS` | When not on port 3000 | Addresses allowed to use the API, as a JSON list |
| `POSTGRES_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `_DB`, `_SSLMODE` | Yes | Database. Use a direct or session connection, not a transaction pooler |
| `SUPABASE_URL`, `_PUBLISHABLE_KEY`, `_SECRET_KEY`, `_JWKS_URL` | Present, can be empty | Picture storage when `PICTOGRAM_STORAGE=supabase` |
| `GROQ_API_KEY`, `LLM_MODEL`, `LLM_FAST_MODEL` | For AI lessons | Language models |
| `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`, `TTS_VOICE` | For new voices and speech practice | Speaks texts that are not recorded, and listens to the child |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | For new pictures | `IMAGE_GENERATION_ENABLED=false` turns this off |
| `FREELLMAPI_*`, `LLM_PROVIDER` | No | Other model routes, see [docs/AI_ENGINE.md](docs/AI_ENGINE.md#inference-routing) |
| `AGENT_MEMORY_ENABLED` | No | Learns presentation preferences, each approved by the caregiver. Off by default, see [docs/MEMORY.md](docs/MEMORY.md) |
| `LANGSMITH_*`, `OTEL_*` | No | Monitoring |

The complete lists are in [`frontend/.env.example`](frontend/.env.example) and [`backend/.env.example`](backend/.env.example).

## Tests and checks

```bash
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

```bash
cd backend
make lint
make test-db
make test
```

From the repository root, `make quality` runs everything on invented data: server tests in a throwaway database, the API types check, app checks and Playwright browser tests on desktop, phone and offline. It needs Docker and Playwright's Chromium (`npx playwright install chromium` in `frontend`). See [docs/QUALITY.md](docs/QUALITY.md).

`make test-db` starts a separate database on port 55432. `make test` erases and rebuilds that one only. The regular tests do not call paid services. The files named `tests/live_*.py` do, and have to be started by name.

## Project structure

```
frontend/
  app/                Pages: landing (/, /fr, /en), setup, child, parent
  components/         Shared interface, game, PIN, sounds, landing page
  lib/                Words, stories, saved data, speech, camera game, API calls
  public/
    assets/           Pictures, mascot, camera models
    audio/yasmin/     The 192 recordings
    audio/fahm/       Game sounds and music
    sw.js             Offline support
  scripts/            Recordings, mascot and camera model
backend/
  app/
    api/v1/           Routes
    ai_engineering/   LangGraph agent, models, pictures, memory
    services/         Application logic
    repositories/     Database queries
    models/ schemas/  Tables and data formats
    core/             Settings, security, monitoring
  alembic/            Database versions
  scripts/            Sample data and service checks
  tests/
  Grafana/            Local monitoring
docs/                 API, AI engine, memory, quality
quality/              Scripts behind make quality
```

## Voice, pictures and camera

**Voice.** Every built-in word, story and instruction is spoken by Yasmin, from files shipped with the app. Other texts, such as a word a parent types or an approved AI lesson, use the server's Azure voice. If there is none, the phone's own Arabic voice speaks.

After changing a word or a story, see what has to be recorded:

```bash
cd frontend
node scripts/audio-list.mjs
```

It prints the text to record in ElevenLabs (voice Yasmin, model Eleven v4) and the command that cuts the recording into words. That command needs `ffmpeg`.

**Pictures.** 158 words and 199 pictures, with versions for a boy and a girl where it matters. They are listed in `frontend/public/assets/pictograms/index.json`.

**Camera.** On devices with WebGPU, SigLIP knows 65 objects, including Tunisian ones such as a darbouka or makroudh. Other devices use MediaPipe, with 8 objects. An adult chooses the objects the family has at home.

After changing a file in `public/assets` or `public/audio`, change the cache name at the top of `public/sw.js`. Otherwise, phones keep the old file.

## Privacy and safety

- **Health answers, family photos and the PIN stay on the device.** They are left out of everything sent to the server.
- **Camera pictures are never saved or sent.** The models run on the device and the browser blocks them from contacting any outside address.
- **The PIN itself is never stored**, only a salted hash. Five wrong tries lock the keypad for a while.
- **Access is per child**: owner, caregiver, therapist or viewer. A stranger gets the same answer as for a child who does not exist.
- **Nothing made by AI reaches the child without an adult's approval.**
- **The app does not persist the child’s audio.** Local practice keeps the current attempt in memory for replay on the device. With a linked profile and an internet connection, each attempt is sent to the server, converted in a temporary file, sent to Azure to recognise the word, then deleted. Only the result and the best guess of what was heard are saved, for the parent to check. Fahm never guesses emotions from the child's face.
- **What does leave the device with an account:** the child's first name, birth year, communication level and board settings, the words and sentences used, game results, speech practice results and the goals you write. Goals and board words go to the language model provider, texts to be spoken and practice recordings go to Azure, and an unsure practice result goes to the language model provider as text.

Use invented profiles for demos and tests.

## Known limits

- Fahm is a hackathon prototype and a communication aid. It does not diagnose, does not replace a speech therapist and has not been clinically validated.
- The pictures and Derja words still need a review by speech therapists and native speakers.
- New texts are spoken by the Azure voice, not by Yasmin.
- The camera game can miss an object, depending on light and angle. The child can always continue with pictures.
- Run one API server only: audio files are kept on its disk.
- Speech recognition is unreliable with children whose speech is hard to understand. The app therefore never gives a score: it says it heard the word, that it was close, or that it is not sure, and the parent can correct it.
- `make lint` still reports 5 errors in the backend.
- On Python 3.13 or newer, the API types check in `make quality` finds one difference of wording, «Unprocessable Content» instead of «Unprocessable Entity». It comes from Python, not from the code. Use Python 3.12 for that check.
- Some technical names still use the project's first name, Kelma: database, services and monitoring.

## Problems and fixes

| Problem | Fix |
| --- | --- |
| `onnxruntime ... can't be installed` during `uv sync` | Your Python is too new. Run `uv sync --locked --python 3.13` |
| The API stops at start with missing fields | Every Clerk, `POSTGRES_` and `SUPABASE_` line from `.env.example` must be present |
| `401` from the API | Use the same Clerk application on both sides, and add the app's address to `CLERK_AUTHORIZED_PARTIES` |
| The browser reports a CORS error | Add the app's address to `CORS_ORIGINS` |
| The camera does not open on a phone | Use an `https` address and allow the camera |
| An old picture or sound keeps coming back | Change the cache name in `public/sw.js` and open the app again |
| Offline does not work | Use `npm run build` and `npm start`, not `npm run dev` |

## More documentation

| Document | Content |
| --- | --- |
| [frontend/README.md](frontend/README.md) | Where things are in the app, and the rules to keep |
| [docs/API.md](docs/API.md) | Routes, roles, errors and data model |
| [docs/AI_ENGINE.md](docs/AI_ENGINE.md) | The agent, model routes, failures and evaluation |
| [docs/MEMORY.md](docs/MEMORY.md) | Learned preferences and experiments |
| [docs/QUALITY.md](docs/QUALITY.md) | The test suite, what it covers and the bugs it found |
| [docs/GATEWAY_CATALOG.md](docs/GATEWAY_CATALOG.md) | Models seen on the optional gateway |
| [Design assets](frontend/public/assets/README.md) | Pictures, palettes and mascot |
| [AGENTS.md](AGENTS.md) | Conventions and how to use the monitoring |

## Contributing

Contributions and feedback are welcome, especially from Tunisian Arabic speakers, accessibility specialists, speech-language professionals and developers.

1. Open an [issue](https://github.com/fedei10/fahm/issues) to discuss a bug, improvement or idea.
2. Fork the repository and create a feature branch.
3. Make your changes and run the relevant lint checks and tests.
4. Submit a [pull request](https://github.com/fedei10/fahm/pulls) explaining what changed and how to verify it.

When modifying the child experience, preserve stable word positions, accessible interactions and the privacy boundaries documented in the frontend and API guides. Use only synthetic data in bug reports and screenshots.

## License

No licence has been chosen for the repository yet. Please ask the maintainers before redistributing the code or artwork, and check the terms of the recordings, pictures and models before any commercial use.

---

<div align="center">
  <img src="frontend/public/assets/mascots/fahm/love.svg" width="85" alt="Fahm's fennec mascot with a heart" />
  <p><strong>Every child deserves to be heard.</strong></p>
  <p>Built for Tunisia, in the language children hear at home.</p>
  <p><a href="https://github.com/fedei10/fahm">Star Fahm on GitHub</a> if you believe in more accessible communication.</p>
</div>

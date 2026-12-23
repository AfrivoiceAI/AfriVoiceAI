# AfriVoiceAI

AfriVoiceAI is an early-stage creative workspace for African creators. It combines a React/Vite web app, a FastAPI API, MongoDB Atlas persistence, and replaceable text, speech, image, and transcription adapters.

> **Status:** MVP, not production-certified. Text, speech, image, and transcription default to demo behavior. Hosted text supports direct Google Gemini API and optional Vercel AI Gateway modes; the Render blueprint selects Gemini, which requires a Google AI Studio API key. The production API and Vercel frontend have been deployed; the Vercel site currently requires team login.

## What is implemented

| Area | Current implementation |
| --- | --- |
| Web client | React, TypeScript, Vite; registration/sign-in, creator workspace, generation form, recent history and monthly usage display |
| Analytics | Vercel Web Analytics is enabled and wired into the frontend. After deploying, view aggregate pageviews, visitors, routes, referrers, countries, device types, browsers and operating systems in the project's Analytics tab; it does not identify individual visitors |
| API | FastAPI; health check, authentication, generations, usage, feedback and consent endpoints |
| Persistence | MongoDB collections for users, generations and feedback; unique email and history indexes |
| Authentication | Email/password, Argon2 password hashing, JWT bearer tokens, and user-defined recovery questions with hashed answers; email reset remains available for accounts not yet enrolled |
| Usage limit | Monthly per-user generation counter, default 30 |
| Text | Demo by default; optional Ollama local adapter; direct Google Gemini and optional Vercel AI Gateway adapters |
| Speech | Edge TTS adapter is available with a configured voice; Kokoro is an optional, resource-intensive local model |
| Transcription | Demo by default; optional Whisper adapter |
| Images | Cloudflare Workers AI FLUX.1-schnell by default, with Pollinations as a fallback; image generation is not surfaced in the UI yet |
| Uploads | Local `uploads` directory mounted at `/media`; not durable production object storage |

Language names in the UI express product intent, not validated model capability. Nigerian English, Pidgin, Yorùbá, Igbo and Hausa require native-speaker evaluation before they can be advertised as supported.

## Architecture

```text
React/Vite browser
        │ HTTPS (VITE_API_URL, bearer token)
        ▼
FastAPI on Render ───── MongoDB Atlas
        │
        ├── Text: demo / Ollama / Google Gemini / optional AI Gateway
        ├── Speech: demo / Edge TTS / optional Kokoro
        ├── Transcription: demo / optional Whisper
        └── Images: Cloudflare Workers AI, with Pollinations fallback
```

The browser never receives an AI provider key. The API owns model credentials and calls providers server-side.

## Local development Guide

### Prerequisites

- Docker Desktop with Docker Compose, or compatible Docker Engine and Compose.
- A modern browser.
- No local model installation is required for the default demo.

### Start the MVP

From the repository root:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Then open:

- Frontend: <http://localhost:5173>
- API health: <http://localhost:8000/health>
- Interactive API docs: <http://localhost:8000/docs>

The default `.env.example` is intended for Docker Compose. Change `JWT_SECRET` before using real accounts. Keep `.env` private; it is ignored by Git.

### Model modes and local storage

`docker compose up` starts demo behavior; it does not download model weights. Keep this mode if local disk, memory, or GPU is limited.

| Mode | Configuration | Local model storage |
| --- | --- | --- |
| Demo | `AI_MODE=demo` | None |
| Google Gemini free tier | `AI_MODE=gemini`, `GOOGLE_GENERATIVE_AI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite` | None; free-tier quotas apply |
| Vercel AI Gateway | `AI_MODE=gateway`, `AI_GATEWAY_API_KEY`, `AI_GATEWAY_MODEL` | None; account verification or paid usage may apply |
| Local text | `AI_MODE=local`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Ollama weights are downloaded locally |

For a no-card hosted option, create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey), keep it server-side as `GOOGLE_GENERATIVE_AI_API_KEY`, and set `AI_MODE=gemini`. The current `gemini-3.5-flash-lite` free tier has usage limits; Google states free-tier content may be used to improve its products. Do not send sensitive or customer-confidential content through that tier. The provider may require project verification depending on region or account.

The optional Vercel AI Gateway adapter requires a Gateway key and an accessible model. Do not paste provider keys into chat, frontend variables, source files, or Git.

The direct-provider AI SDK example can be run locally after adding a Google API key to `frontend/.env.local`:

```powershell
Push-Location frontend
npm run gemini:example
Pop-Location
```

For local Ollama testing, use the optional Compose profile:

```powershell
docker compose --profile local-ai up --build
docker compose exec ollama ollama pull llama3.2:3b
```

Set `AI_MODE=local` in `.env` and restart the API to use the downloaded model. **The model pull uses local disk space**; check the current model size and available storage before downloading. Ollama data persists in the `ollama_data` Docker volume.

### Optional speech, image and transcription adapters

These optional adapters may require large downloads, native system packages, or a suitable GPU:

- Speech: `edge-tts` is included in the standard backend requirements and makes speech requests to Microsoft's online Edge TTS service; set `TTS_PROVIDER=edge`. Its default voice is `en-NG-EzinneNeural`. This avoids loading Kokoro model weights into the Render instance. Edge TTS requires outbound network access and should not be treated as a guaranteed or officially supported API. To use the optional local Kokoro model instead, install `backend/requirements-audio.txt` and set `TTS_PROVIDER=kokoro`.
- Transcription: `backend/requirements-audio.txt`; set `ASR_PROVIDER=whisper` and choose `WHISPER_MODEL`.
- Images: set `IMAGE_PROVIDER=cloudflare` (the default) and configure the Cloudflare variables below. Pollinations is used automatically if Cloudflare fails and does not require credentials:

  ```dotenv
  IMAGE_PROVIDER=cloudflare
  CLOUDFLARE_ACCOUNT_ID=your-cloudflare-account-id
  CLOUDFLARE_API_TOKEN=your-workers-ai-api-token
  CLOUDFLARE_IMAGE_MODEL=@cf/black-forest-labs/flux-1-schnell
  ```

Ask before installing optional dependencies or downloading weights on a resource-limited computer. No African-language speech or transcription quality is claimed without evaluation.

## Configuration

The backend reads environment variables using `backend/app/core/config.py`. `.env.example` documents the local defaults.

| Variable | Purpose | Default / notes |
| --- | --- | --- |
| `ENVIRONMENT` | Deployment environment label | `development` |
| `API_PREFIX` | Versioned API prefix | `/api/v1` |
| `MONGODB_URL` | Mongo connection string | Compose uses `mongodb://mongo:27017`; keep production value secret |
| `MONGODB_DATABASE` | Database name | `afrivoice` |
| `JWT_SECRET` | Signs access tokens | Replace the development placeholder; never expose or commit |
| `JWT_ALGORITHM` | JWT signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime | `1440` |
| `FRONTEND_URL` | Frontend base URL used in password reset links | `http://localhost:5173`,`https://afri-voice-ai.vercel.app/` |
| `SMTP_HOST`, `SMTP_PORT` | SMTP server for legacy password reset email | Host required; port defaults to `587` with STARTTLS |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | Optional SMTP login | Set both or leave both empty |
| `SMTP_FROM_EMAIL` | Sender address for email reset fallback | Required to enable email reset |
| `CORS_ORIGINS` | Comma-separated exact browser origins | `http://localhost:5173`, `https://afri-voice-ai.vercel.app/` |
| `AI_MODE` | Text mode: `demo`, `local`, `gateway` or `gemini` | `demo` locally; Render blueprint uses `gemini` |
| `GOOGLE_GENERATIVE_AI_API_KEY` | Server-side Google AI Studio credential | Required for Gemini mode |
| `GEMINI_MODEL` | Gemini API model ID | `gemini-3.5-flash-lite` |
| `AI_GATEWAY_API_KEY` | Server-side AI Gateway credential | Required only for Gateway mode |
| `AI_GATEWAY_MODEL` | Exact current Gateway model ID | Required only for Gateway mode |
| `OLLAMA_BASE_URL` | Ollama API URL | `http://ollama:11434` in Compose |
| `OLLAMA_MODEL` | Local Ollama model tag | `llama3.2:3b` |
| `TTS_PROVIDER` | Speech adapter | `demo`, `edge` or optional `kokoro`; Render blueprint selects `edge` |
| `EDGE_TTS_VOICE` | Voice used by the Edge TTS adapter | `en-NG-EzinneNeural` |
| `ASR_PROVIDER` | Transcription adapter | `demo` or optional `whisper` |
| `WHISPER_MODEL` | Whisper model size/tag | `base` |
| `IMAGE_PROVIDER` | Image provider | `cloudflare` by default; `demo` disables hosted image generation. `pollinations` remains accepted as a legacy alias for the Cloudflare-first flow. |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account that has Workers AI enabled | Required for Cloudflare image generation |
| `CLOUDFLARE_API_TOKEN` | Server-side Cloudflare API token authorized to run Workers AI | Required for Cloudflare image generation; keep private |
| `CLOUDFLARE_IMAGE_MODEL` | Cloudflare Workers AI image model ID | `@cf/black-forest-labs/flux-1-schnell` |
| `MONTHLY_GENERATION_LIMIT` | Monthly generation allowance | `30` |
| `MAX_UPLOAD_MB` | Maximum audio upload size | `15` |
| `VITE_API_URL` | Frontend API base URL, build-time | `http://localhost:8000/api/v1` for local development |

## API endpoints

Except for health and authentication, endpoints require `Authorization: Bearer <access_token>`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | API and MongoDB connectivity |
| `GET` | `/` | API name and docs link |
| `POST` | `/api/v1/auth/register` | Create account with a recovery question and return a JWT |
| `POST` | `/api/v1/auth/login` | Authenticate and return a JWT |
| `PUT` | `/api/v1/auth/recovery-question` | Set or update the signed-in user's recovery question |
| `POST` | `/api/v1/auth/recovery-question` | Retrieve the question for password recovery |
| `POST` | `/api/v1/auth/reset-password-question` | Reset a password after answering its recovery question |
| `POST` | `/api/v1/auth/forgot-password` | Email a one-hour, single-use reset link for accounts without a recovery question |
| `POST` | `/api/v1/auth/reset-password` | Set a new password using a valid reset token |
| `POST` | `/api/v1/generations` | Generate `text`, `speech` or `image`; persist the result |
| `GET` | `/api/v1/generations` | Return the user's latest 50 generations |
| `GET` | `/api/v1/generations/usage` | Return monthly usage and limit |
| `POST` | `/api/v1/generations/transcribe` | Upload an audio file for transcription |
| `POST` | `/api/v1/feedback` | Submit a rating and optional comment |
| `PUT` | `/api/v1/consent` | Update consent preference fields |

## Current deployment

- **API:** Render web service `afrivoice-api2` (as shown in the Render dashboard), rooted at `backend`, pinned to Python `3.11.14`; the repository blueprint currently names its service `afrivoice-api`.
- **Frontend:** Render site `afrivoice-ai-9mzt.onrender.com`, rooted at `frontend`, Vite build; `VITE_API_URL` points to the Render API.
- **Production frontend origin:** `https://afrivoice-ai-9mzt.onrender.com`
- **CORS:** Render `CORS_ORIGINS` must include the exact frontend origin (`https://afrivoice-ai-9mzt.onrender.com`) and any deliberate local/preview origins. The blueprint also retains the prior Vercel origins.
- **Prior Vercel site:** Deployment Protection is enabled; visitors must be authorized team members.
- **Render free instance:** May spin down during inactivity, causing cold-start delays.

For MongoDB Atlas, allow only the backend's current Render outbound ranges and any developer workstation IPs that need access. Render ranges are region-specific and may change; verify them in the Render service's **Connect → Outbound** panel. Do not leave `0.0.0.0/0` enabled after temporary testing.

## Deploy and operate

### Render API

The repository includes `render.yaml` and `.python-version`. The service uses:

```text
Root directory: backend
Build command: pip install -r requirements.txt && if [ "$TTS_PROVIDER" = "kokoro" ] || [ "$ASR_PROVIDER" = "whisper" ]; then pip install -r requirements-audio.txt; fi
Start command: uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Configure `MONGODB_URL`, `JWT_SECRET`, `CORS_ORIGINS`, `GOOGLE_GENERATIVE_AI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, and `CLOUDFLARE_API_TOKEN` in Render's environment settings. The blueprint sets `IMAGE_PROVIDER=cloudflare` and the default Cloudflare model; add the two Cloudflare credentials to the existing `afrivoice-api2` service if it is still the deployed service. The blueprint selects `TTS_PROVIDER=edge` and `EDGE_TTS_VOICE=en-NG-EzinneNeural`; `edge-tts` is already installed by `requirements.txt`, so no large audio-model dependency is needed for this provider. Since the dashboard service is named `afrivoice-api2` but the repository blueprint names its service `afrivoice-api`, set these two variables in the existing `afrivoice-api2` service's **Environment** settings and redeploy; do not assume a blueprint sync will target that existing service. Use `TTS_PROVIDER=kokoro` or `ASR_PROVIDER=whisper` only when you intend to install the optional audio dependencies. Email reset is a fallback for accounts that have not enrolled in question recovery; configure `SMTP_HOST`, `SMTP_FROM_EMAIL`, and (when required by the mail provider) both `SMTP_USERNAME` and `SMTP_PASSWORD`. Render Free services block outbound ports 25, 465 and 587, so use a provider-supported alternate port such as 2525 or a paid service plan for SMTP. The blueprint sets the production frontend URL and default SMTP port, along with `AI_MODE=gemini` and `GEMINI_MODEL=gemini-3.5-flash-lite`. Keep provider credentials on the server. Installing the optional audio packages can substantially increase build size and may exceed free-service resource limits.

Recovery questions are not as strong as verified email or MFA. Encourage a private, non-guessable answer; answers are normalized and stored as password hashes, and repeated wrong answers trigger a temporary cooldown. Existing users can enroll from the workspace after signing in. New registrations must set a recovery question and answer.

### Frontend

Configure the frontend service with project root `frontend`, a Vite build, and set:

```text
VITE_API_URL=https://afrivoice-api.onrender.com/api/v1
```

`VITE_API_URL` is embedded during the Vite build. Redeploy the frontend after changing it. In the Render API service's environment settings, make sure `CORS_ORIGINS` includes the frontend's exact origin (no trailing slash), then redeploy the API. The Render blueprint includes the current frontend origin; existing services may need their environment value updated in the dashboard.

## Security, privacy and limitations

- Never commit `.env`, database connection strings, JWT secrets, or model-provider keys.
- Do not use wildcard CORS for a credentialed API; allow exact origins.
- The current consent schema stores separate platform-use, evaluation and model-training booleans. A complete consent UI, withdrawal flow, retention policy and account deletion are not yet implemented.
- Generation quota is an MVP counter, not a billing system or abuse-prevention rate limiter.
- The browser stores JWTs in `localStorage`; review the authentication design before a public launch.
- Media currently uses local disk and may be lost on redeploy/restart. Use private object storage and signed access for production.
- Admin tools, moderation, payment flows, email verification, background jobs, observability and comprehensive tests are not implemented.
- Do not accept community voice contributions until explicit consent, retention, withdrawal, access control and deletion are implemented.
- Model and dataset licensing, provider data retention, and supported-language claims must be reviewed before commercial use.

See [docs/PRD.md](docs/PRD.md) for product goals, user requirements, acceptance criteria, privacy requirements and the roadmap. [docs/PRODUCT_NOTES.md](docs/PRODUCT_NOTES.md) summarizes current boundaries.

## Model and dependency references

- [Vercel AI Gateway models](https://ai-gateway.vercel.sh/v1/models) and [Gateway API docs](https://vercel.com/docs/ai-gateway)
- [Google AI Studio API keys](https://aistudio.google.com/apikey), [Gemini models](https://aistudio.google.com/docs/models), and [Gemini pricing and data-use terms](https://aistudio.google.com/docs/pricing)
- [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md)
- [Kokoro-82M model card](https://huggingface.co/hexgrad/Kokoro-82M)
- [Whisper repository](https://github.com/openai/whisper)
- [FLUX.1-schnell model card](https://huggingface.co/black-forest-labs/FLUX.1-schnell)

Review model weights, code, voice assets, datasets and dependency licenses separately. A model license does not demonstrate language quality, dataset consent, or commercial suitability.

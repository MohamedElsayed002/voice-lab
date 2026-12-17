# Voice Lab

Voice Lab is a web studio for generating and managing speech from text. The Next.js client lives in `client/`; the FastAPI service in `server/` handles authentication, voice and generation APIs, provider orchestration, and persistence. PostgreSQL is managed through Alembic migrations, and generated audio uses the configured storage backend. TTS currently includes Chatterbox and OpenAI providers, with a mock provider for development.

## Recent project work

The recent history (November 23–29, 2026) shows this progression:

- **Authentication:** Added Google and GitHub OAuth, then revised client session, login, logout, and account flows. The backend exchanges OAuth identities for application sessions; do not silently link accounts based only on matching email addresses.
- **Generation history and metadata:** Added persisted generation records, voice references, history playback, and controls/metadata for generation settings.
- **Studio and localization:** Expanded the studio UI and marketing pages, added provider-aware TTS controls, country flags, and Arabic/German translations.
- **Provider architecture:** Refactored provider selection and audio generation, added an alternate Chatterbox implementation and OpenAI voice support, and made generation records support provider selection and optional voice association.
- **Credentials and optional fields:** Added provider credential settings and adjusted generation metadata and UI handling for optional values.
- **Contributor workflow:** Added the `repo-workflow` skill under `.agents/skills/`.

These points summarize recent merged commit history, which is available in this checkout; PR numbers, review discussions, and exact PR boundaries were not available locally. Verify those details on GitHub before citing this as a PR-by-PR list.

## Working in this repository

- Start the client from `client/` with `npm run dev`; start the API from `server/` with `python -m uvicorn app.main:app --reload`. See each directory's README for environment setup.
- Keep credentials in local environment files; never commit them. Backend OAuth setup is documented in `server/THIRD_PARTY_AUTH.md`.
- When changing database models, create and apply an Alembic migration from `server/`. Regenerate client API types from a running API with `npm run api:generate` in `client/` when its OpenAPI schema changes.
- Before editing Next.js code, follow the version-specific guidance in `client/AGENTS.md` and read the relevant installed Next.js documentation under `client/node_modules/next/dist/docs/`.
- Treat the recent-history summary as a guide to project direction, not as a substitute for checking current code, migrations, and provider behavior.

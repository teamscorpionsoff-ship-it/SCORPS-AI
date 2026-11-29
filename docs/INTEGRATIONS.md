# Integrations

## LLM

Default provider is `demo`. To enable Groq, set `LLM_PROVIDER=groq`, `GROQ_API_KEY`, and `GROQ_MODEL_ID` in the backend environment. Gemini settings exist but no live adapter is implemented. Do not enable billing; free access and model quotas must be checked with the provider at setup time. The application currently does not make provider requests.

## Google

Gmail sending and read-only Calendar use separate OAuth connections with encrypted token storage and refresh. Optional Calendar reminders request a separate owned-events write grant and create only the exact event approved in the workspace. Drive is not implemented. See GOOGLE_SETUP.md for scopes, consent, redirect configuration, testing limits and current verification status. Calendar write access and actual reminder delivery must not be claimed verified until real consent and an explicitly approved event test succeed.

## Search and storage

Live search is not implemented. The Source Reader can fetch public HTTPS pages and extract text, but it is not a search engine. Production stores original documents in private Supabase Storage. Local development uses UPLOAD_DIR. Existing text-only records have no original attachment. Extracted document text uses the configured SQL database.

## Free deployment evaluation (checked 2026-11-23)

Streamlit Community Cloud documents free deployment. Render documents free web services, but services sleep after 15 minutes idle and the filesystem is ephemeral. Its free PostgreSQL expires after 30 days, so it does not satisfy durable production database requirements. Supabase's current Free plan includes PostgreSQL (500 MB) and file storage (1 GB), but pauses inactive projects after seven days and does not include automatic backups. These are prototype tiers, not guaranteed production availability. The backend supports PostgreSQL. Validate the hosted database and its credentials before deployment.


## Live Groq chat
Set LLM_PROVIDER=groq, GROQ_MODEL_ID to a currently supported model, and GROQ_API_KEY only on the backend. GROQ_FREE_TIER_CONFIRMED=true requires the operator to verify the account is Free with no usage-based billing. Calls have a 45-second response timeout, at most 1000 completion tokens, and no automatic retries or provider switching. Only the current user message and up to six recent messages (3000 characters each) are sent. Stored memories and documents are not sent. Live chat cannot execute tasks or external tools; use the Tasks UI for writes. Provider failures return sanitized 503 errors instead of fabricated demo answers.

Run python -m scripts.evaluate_hosted_llm for a randomized 5–20-case evaluation (up to the available bank size). It records exact model, seed, case IDs, category coverage, observable outputs, deterministic JSON/instruction results and pending rubric review. No real user data is used. Tool-calling acceptance remains inconclusive because the chat adapter executes no tools.


## Chat reliability
GET /api/chat/history requires authentication and returns only the current user’s last 100 messages in chronological order. Signing back in reloads history; this does not provide browser-persistent login. Only successful live exchanges are recorded as completed messages. Failed prompts remain visible for manual retry.

Live model attempts reserve quota transactionally before provider calls: AI_USER_HOURLY_LIMIT defaults to 20 per rolling hour and AI_GLOBAL_DAILY_LIMIT to 200 across all users per rolling 24 hours. The database ledger survives redeploys; failures consume allowance, denied reservations roll back, and no paid fallback is used. Limits are application safeguards and do not guarantee Groq quota availability. Provider quotas can be lower or shared with other clients.


## Wikipedia research
Set WEB_SEARCH_PROVIDER=wikipedia to enable authenticated POST /api/research/search. No WEB_SEARCH_API_KEY is required for this mode. Queries (2–300 characters) are sent to the fixed English Wikipedia Action API endpoint, with a project-identifying User-Agent, bounded timeouts, no redirects and at most five results. The UI displays plain-text excerpts and links constructed only from validated numeric page IDs, plus retrieval timestamps. No LLM calls or fabricated citations are used. This is encyclopedia search, not general web/news search, and it is separate from Assistant chat. Public HTTPS page reading remains available under Research.

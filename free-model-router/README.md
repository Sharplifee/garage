# Free model router

One door to free AI models, so no tool pays for a model call. There are two copies.

## 1. Database function `llm-free` (not copied here)

- Lives and runs on the Corpus HQ database as the function named `llm-free`. Built Nov 24, 2026.
- Accepts the same request shapes as Anthropic and OpenAI and answers in the same shape.
- Order: Google free models, then Groq, then OpenRouter free models. No paid providers.
- Every call is written to the table `llm_free_log`.
- On Dec 9, 2026 it had served 48 calls in the past 24 hours with no failures.
- To read its code, open the function `llm-free` in the Corpus HQ database project. It is not copied here because the only way to copy it today is by hand, and a hand copy of running code can carry mistakes.

## 2. Cloud computer gateway (code is here)

- `cloud-computer-gateway/server.js`, copied Dec 9, 2026 from `/srv/projects/llm-gateway`. Built Nov 23, 2026.
- Used by the Scribbly and Amplify jobs on the cloud computer. Same order of providers.
- Its keys sit in a `.env` file beside it on the cloud computer. That file is not here.

# Delivery and walkthrough

## Part 1 checklist

- [ ] Shareable GitHub repository with tests, migrations, lockfile, environment example and setup instructions.
- [ ] README includes local commands, configuration table, schema summary, valid transitions, assumptions, authentication, both bonus algorithms, test commands and limitations.
- [ ] Public HTTPS base URL. Configure PostgreSQL and Redis privately. Run migrations before serving traffic. Bind to 0.0.0.0 and the host-provided port. Verify from outside the development machine.
- [ ] Live Swagger/OpenAPI or exported Postman JSON demonstrating every endpoint with actual live requests and responses. For Swagger, include captured examples in the operation documentation and link a sanitized proof/live-examples.md from the README. Check that the server URL resolves to the live host.
- [ ] Send a temporary demo key privately to the reviewers. Keep it out of git, videos, shared collection variables and public docs. Rotate it after review.
- [ ] Save proof/rate-limit.txt or a screenshot. Document the configured threshold, time window, UTC date and deployment host.

## Bounded quota demonstration

On your own deployment use a fresh window and synthetic data. Start with a new idempotency key and send the same valid create sequentially up to the configured limit plus one. Stop at the first 429. Do not run an open-ended loop. Record attempt, status, replay indicator and Retry-After without printing credentials. After the indicated delay, retry once and confirm the original order ID. Capture the real output. With a default limit of 20 and no competing traffic the expected rejection is attempt 21.

## Recording outline for Arjun

| Time | Show and explain |
|---|---|
| 0–1 min | Open the deployed host and explain the store operator workflow. Keep credentials masked. |
| 1–4 min | Use Postman or curl live. Create, list, read, edit, cancel and retrieve again. Show an invalid transition and a missing key. |
| 4–6 min | Replay a create, change the payload under the same key and show the live rate-limit evidence. |
| 6–8 min | Walk through the transaction, state rules, migration and a concurrency test. Explain a trade-off in your own words. |
| 8–10 min | Present the separate Part 2 Shopify diagram. Trace an event through downtime, retry, deduplication and monitoring. |

## Whole assignment reminders

The employer also requires a separate Shopify webhook design write-up covering event receipt and storage, retries, deduplication and monitoring. Embed an actual diagram image in that document. A text diagram alone is insufficient.

Record 8–12 minutes and share via Loom or Google Drive. Check link permissions. Submit within 5–7 days of receiving the brief. Address both ashutosh@codetocouture.com and hr@codetocouture.com. The subject must contain the exact code **BE-CTC-2026**. Include the repository, public API, documentation, proof, video and design document links. These are reminders, not authorization to send email.

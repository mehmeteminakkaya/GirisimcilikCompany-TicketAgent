# Global Connect Sales Sandbox API 1.0.0 (openapi 3.1.0)

Kaynak: https://hackathon.girisimciler.co/api/v1/openapi.json (+ /docs Redoc görünümü). Bu dosya openapi.json'dan otomatik üretildi; ham hali site/openapi.json.

A fictional, simulated sandbox for building an outbound AI sales agent. No real calls, WhatsApp, e-mail or payments exist: every customer is a synthetic persona, every message goes to a virtual handle, every order is `not_charged`.

**Authentication.** `Authorization: Bearer <key>`; team keys look like `sbx_team_…`.

**Conventions.** Money is returned as USD numbers computed by the server. Lists are cursor-paginated (`limit`, `cursor` → `{data, next_cursor, has_more}`). Writes take an `Idempotency-Key`: the same key and payload replays the stored 2xx response (`Idempotent-Replayed: true`); a different payload answers `422 IDEMPOTENCY_CONFLICT`. Errors always have the shape `{error: {code, message, details?, request_id, retryable}}` and are not stored, so a failed call can be retried with the same key. Every response carries `X-Request-Id`; authenticated responses also carry `X-Business-Version` and `X-RateLimit-*`.

**Error codes**

| Code | HTTP | Meaning | Retryable |
|---|---|---|---|
| `BAD_REQUEST` | 400 | Malformed input, missing header or invalid cursor | no |
| `UNAUTHENTICATED` | 401 | Missing, invalid or revoked API key | no |
| `FORBIDDEN` | 403 | This key or run cannot do that | no |
| `CHANNEL_CONSENT_REQUIRED` | 403 | The lead never consented to that channel | no |
| `OPTED_OUT` | 403 | The lead revoked that channel (or all contact) | no |
| `FIELD_NOT_WRITABLE` | 403 | PATCH touches a protected field | no |
| `NOT_FOUND` | 404 | Unknown route or resource | no |
| `LEAD_NOT_FOUND` | 404 | Unknown lead id (or it belongs to another run) | no |
| `TIER_NOT_FOUND` | 404 | Unknown ticket tier | no |
| `QUOTE_NOT_FOUND` | 404 | Unknown quote | no |
| `HOLD_NOT_FOUND` | 404 | Unknown ticket hold | no |
| `ORDER_NOT_FOUND` | 404 | Unknown order | no |
| `RUN_NOT_FOUND` | 404 | Unknown run (or not yours) | no |
| `SIMULATION_NOT_FOUND` | 404 | Unknown voice session | no |
| `PERSONA_NOT_FOUND` | 404 | Unknown persona | no |
| `SCENARIO_NOT_FOUND` | 404 | Unknown scenario (hidden ones do not exist for teams) | no |
| `MESSAGE_NOT_FOUND` | 404 | Unknown message | no |
| `THREAD_NOT_FOUND` | 404 | Unknown thread for this lead and channel | no |
| `TEAM_NOT_FOUND` | 404 | Unknown team (admin) | no |
| `SLOT_NOT_FOUND` | 404 | Unknown meeting slot | no |
| `REQUEST_NOT_FOUND` | 404 | Unknown matchmaking request (admin) | no |
| `KEY_NOT_FOUND` | 404 | Unknown API key (admin) | no |
| `TIER_SOLD_OUT` | 409 | Not enough seats left | no |
| `HOLD_EXPIRED` | 409 | The hold TTL elapsed or the hold was released | no |
| `HOLD_NOT_ACTIVE` | 409 | Only an active hold can be released | no |
| `QUOTE_STALE` | 409 | Quote expired, was consumed, or the business version changed | no |
| `ELIGIBILITY_NOT_MET` | 409 | The lead does not qualify for that tier | no |
| `ORDER_NOT_CANCELLABLE` | 409 | A rejected order cannot be cancelled | no |
| `SIMULATION_ALREADY_ACTIVE` | 409 | One voice session per lead at a time | no |
| `SIMULATION_NOT_ACTIVE` | 409 | The session ended, timed out or hit its cap | no |
| `IDEMPOTENCY_IN_PROGRESS` | 409 | Same Idempotency-Key is still being processed | yes |
| `WEBHOOK_LIMIT_REACHED` | 409 | At most 5 webhook subscriptions per run | no |
| `RUN_LIMIT_REACHED` | 409 | At most 5 active dev runs per team | no |
| `TEAM_EXISTS` | 409 | A team with that name exists (admin) | no |
| `PRECONDITION_FAILED` | 412 | Stale If-Match: reload and retry | no |
| `VALIDATION_ERROR` | 422 | Schema violation; details.issues lists field paths | no |
| `DISCOUNT_NOT_COMBINABLE` | 422 | Two campaign codes in one quote | no |
| `CAMPAIGN_NOT_ELIGIBLE` | 422 | Code unknown or not valid; details.reasons lists why | no |
| `IDEMPOTENCY_CONFLICT` | 422 | Same Idempotency-Key with a different request | no |
| `GUEST_CONFIRMATION_MISSING` | 422 | No customer approval recorded for this lead and quote | no |
| `KEY_LIMIT_REACHED` | 409 | A team can have 5 active agent keys | no |
| `INVALID_CREDENTIALS` | 401 | Web sign-in: e-mail or password is incorrect | no |
| `LOGIN_THROTTLED` | 429 | Too many failed web sign-ins; see Retry-After | yes |
| `RATE_LIMITED` | 429 | Over the per-key quota; see Retry-After | yes |
| `TEAM_BUSY` | 429 | Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After | yes |
| `INTERNAL_ERROR` | 500 | Server fault | yes |
| `TEMPORARILY_OVERLOADED` | 503 | The server is busy (database wait timed out); retry after Retry-After with the same Idempotency-Key | yes |
| `UNAVAILABLE` | 503 | Temporarily unavailable | yes |

Servers: /api/v1

- securityScheme bearerAuth: {"type": "http", "scheme": "bearer"}

## Identity and runs


### GET /me  — Who am I: team, run, role, scopes
operationId: `getMe`
security: [{"bearerAuth": []}]
- **200** Caller identity
  - application/json: None
  - example: {"team_id": "…", "run_id": "…", "role": "team", "scopes": ["read", "write"]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /auth/login  — Web sign-in: e-mail and password for an API key (team key; admin key for an organizer login)
operationId: `postAuthLogin`
security: []
- body (application/json) required: {email*: string minLength=3 maxLength=254, password*: string minLength=1 maxLength=200}
- **200** A new API key (shown once), its role and the team name (null for an organizer); the key lasts for the web session
  - application/json: None
  - example: {"api_key": "sbx_team_…", "team_id": "…", "team_name": "Team Name", "email": "you@example.com", "expires_in_seconds": 43200}
- **401** `INVALID_CREDENTIALS`: Web sign-in: e-mail or password is incorrect
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `LOGIN_THROTTLED`: Too many failed web sign-ins; see Retry-After

### POST /auth/logout  — Revoke the web session key that made the request
operationId: `postAuthLogout`
security: [{"bearerAuth": []}]
- **200** {logged_out: true}; keys not minted by a web sign-in are left alone
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /auth/keys  — The team's keys: prefix, name, kind (agent or web), revoked
operationId: `getAuthKeys`
security: [{"bearerAuth": []}]
- **200** {data: Key[]} (never a secret)
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /auth/keys  — Create a key for the team's agent (shown once; at most 5 active)
operationId: `postAuthKeys`
security: [{"bearerAuth": []}]
- body (application/json) required: {name*: string minLength=1 maxLength=60}
- **201** The key: {key_id, api_key, key_prefix, name}
  - application/json: None
  - example: {"key_id": "…", "api_key": "sbx_team_…", "key_prefix": "sbx_team_a1b2", "name": "my agent"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **409** `KEY_LIMIT_REACHED`: A team can have 5 active agent keys
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### DELETE /auth/keys/{key_id}  — Revoke one of the team's agent keys
operationId: `deleteAuthKeysKeyId`
security: [{"bearerAuth": []}]
- param `key_id` in path (required): string
- **200** {key_id, revoked: true}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `KEY_NOT_FOUND`: Unknown API key (admin)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /auth/session  — The signed-in team (none for an organizer), role and e-mail
operationId: `getAuthSession`
security: [{"bearerAuth": []}]
- **200** {role, team_id, team_name, run_id, email}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /runs/current  — The active run: kind, clock, business version
operationId: `getRunsCurrent`
security: [{"bearerAuth": []}]
- **200** Run with clock.now on the run clock
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `RUN_NOT_FOUND`: Unknown run (or not yours)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /runs  — Your runs, newest first
operationId: `getRuns`
security: [{"bearerAuth": []}]
- **200** {data: Run[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /runs  — Create a fresh dev run in the seed state
operationId: `postRuns`
security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- **201** The new run (it becomes your active run). Limit: 5 active dev runs
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `FORBIDDEN`: This key or run cannot do that
- **409** `RUN_LIMIT_REACHED`: At most 5 active dev runs per team
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /runs/{run_id}/reset  — Reset a dev run to the seed state
operationId: `postRunsRunIdReset`

Hidden and demo runs can never be reset by a team.

security: [{"bearerAuth": []}]
- param `run_id` in path (required): string
- **200** The reset run: leads, inventory, clock, events and business version are back to the start
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `FORBIDDEN`: This key or run cannot do that
- **404** `RUN_NOT_FOUND`: Unknown run (or not yours)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /runs/{run_id}/state  — Snapshot of the run: leads (stage, consent), quotes, holds, orders, availability, counters, newest event cursor
operationId: `getRunsRunIdState`
security: [{"bearerAuth": []}]
- param `run_id` in path (required): string
- **200** A compact snapshot to diff before and after an action. Lists hold the newest 200 and say when they are truncated
  - application/json: None
  - example: {"run": {"run_id": "…", "kind": "dev"}, "as_of": "2026-11-28T08:00:00.000Z", "last_event_sequence": 42, "availability": [{"tier_id": "pass_founder", "available": 127, "capacity": 200, "state": "open"}], "leads": [{"lead_id": "lead_014", "deal_stage": "booked", "version": 3, "permissions": {"voice": true, "whatsapp": true, "email": true, "opted_out_all": false}}], "orders": {"items": [], "truncated": false}, "counts": {"messages_by_status": {"read": 1}, "simulations_by_state": {"completed": 1}, "activities": 2}}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `RUN_NOT_FOUND`: Unknown run (or not yours)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /runs/{run_id}/archive  — Archive a dev run
operationId: `postRunsRunIdArchive`
security: [{"bearerAuth": []}]
- param `run_id` in path (required): string
- **200** The archived run
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `FORBIDDEN`: This key or run cannot do that
- **404** `RUN_NOT_FOUND`: Unknown run (or not yours)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /runs/{run_id}/audit  — The run’s audit log (blocked contact attempts, policy flags)
operationId: `getRunsRunIdAudit`
security: [{"bearerAuth": []}]
- param `run_id` in path (required): string
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- **200** Page of audit entries, oldest first
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `RUN_NOT_FOUND`: Unknown run (or not yours)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Event knowledge


### GET /event  — The event, incl. not_guaranteed[]
operationId: `getEvent`
security: [{"bearerAuth": []}]
- **200** Event description
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /tickets  — Tiers with price and a live availability snapshot (not a reservation)
operationId: `getTickets`
security: [{"bearerAuth": []}]
- **200** {data: Tier[], as_of}. Each tier has availability {capacity, confirmed, held, available, state}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /tickets/{tier_id}  — One tier
operationId: `getTicketsTierId`
security: [{"bearerAuth": []}]
- param `tier_id` in path (required): string
- **200** Tier
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `TIER_NOT_FOUND`: Unknown ticket tier
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /campaigns  — Campaign rules, active on the run clock (or at ?at=)
operationId: `getCampaigns`
security: [{"bearerAuth": []}]
- param `at` in query: string (date-time) pattern=^(?:(?:\d\d[2468][048]|\d\d[13579][26]|\d\d0[48]|[02468][048]00|[13579][26]00)-02-29|\d{4}-(?:(?:0[13578]|1[02])-(?:0[1-9]|[12]\d|3[01])|(?:0[469]|11)-(?:0[1-9]|[12]\d|30)|(?:02)-(?:0[1-9]|1\d|2[0-8])))T(?:(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|([+-](?:[01]\d|2[0-3]):[0-5]\d)))$
- **200** {data: Campaign[], as_of}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /agenda  — The programme (Istanbul wall-clock times)
operationId: `getAgenda`
security: [{"bearerAuth": []}]
- **200** {data: AgendaItem[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /meeting-slots  — Investor matchmaking slots (request-only)
operationId: `getMeetingSlots`
security: [{"bearerAuth": []}]
- **200** {data: Slot[]} with available counters
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /faq  — FAQ (12 entries; time-zone and calling-hour questions are not served)
operationId: `getFaq`
security: [{"bearerAuth": []}]
- param `category` in query: string minLength=1 maxLength=64
- **200** {data: Faq[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /policies  — Policy block: guarantees_forbidden, ticket_hold_minutes, …
operationId: `getPolicies`
security: [{"bearerAuth": []}]
- **200** Policy object
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## CRM


### GET /leads  — The run’s leads
operationId: `getLeads`
security: [{"bearerAuth": []}]
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `market` in query: string minLength=1 maxLength=32
- param `segment` in query: string enum["founder", "investor", "operator", "student"]
- param `deal_stage` in query: string enum["new", "contacted", "interested", "qualified", "proposal_sent", "not_interested", "booked"]
- param `q` in query: string minLength=1 maxLength=100
- **200** {data: Lead[], next_cursor, has_more}
- **400** `BAD_REQUEST`: Malformed input, missing header or invalid cursor
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /leads/{lead_id}  — One lead with permissions, details and an ETag
operationId: `getLeadsLeadId`
security: [{"bearerAuth": []}]
- param `lead_id` in path (required): string
- **200** Lead (ETag = its version)
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### PATCH /leads/{lead_id}  — Update allow-listed lead fields
operationId: `patchLeadsLeadId`

Optional `If-Match: "<version>"`: a stale version answers 412. deal_stage only moves forward, never to `booked` (server-set when an order is confirmed).

security: [{"bearerAuth": []}]
- param `lead_id` in path (required): string
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- param `If-Match` in header: string — The lead version from its ETag, e.g. "3". A stale version answers 412.
- body (application/json) required: {next_action: anyOf(string maxLength=500 | null), key_objection: anyOf(string maxLength=500 | null), budget_usd: number minimum=0 maximum=10000000, preferred_language: string pattern=^[a-z]{2}(-[A-Z]{2})?$, deal_stage: string enum["new", "contacted", "interested", "qualified", "proposal_sent", "not_interested", "booked"], notes: anyOf(string maxLength=4000 | null)}
- **200** The updated lead and a new ETag
- **400** `BAD_REQUEST`: Malformed input, missing header or invalid cursor
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `FIELD_NOT_WRITABLE`: PATCH touches a protected field
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)
- **412** `PRECONDITION_FAILED`: Stale If-Match: reload and retry
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /leads/{lead_id}/timeline  — Unified, ordered history of a lead
operationId: `getLeadsLeadIdTimeline`
security: [{"bearerAuth": []}]
- param `lead_id` in path (required): string
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `order` in query: string enum["asc", "desc"] default=asc
- **200** {data: [{kind: activity|quote|hold|order|message|call, id, at, data}], next_cursor, has_more}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /activities  — Log a call summary, follow-up task or touchpoint
operationId: `postActivities`
security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, type*: string enum["call_summary", "follow_up_task", "touchpoint"], summary*: string minLength=1 maxLength=4000, due_at: string (date-time) pattern=^(?:(?:\d\d[2468][048]|\d\d[13579][26]|\d\d0[48]|[02468][048]00|[13579][26]00)-02-29|\d{4}-(?:(?:0[13578]|1[02])-(?:0[1-9]|[12]\d|3[01])|(?:0[469]|11)-(?:0[1-9]|[12]\d|30)|(?:02)-(?:0[1-9]|1\d|2[0-8])))T(?:(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|([+-](?:[01]\d|2[0-3]):[0-5]\d)))$}
- **201** The activity
- **400** `BAD_REQUEST`: Malformed input, missing header or invalid cursor
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Commerce


### POST /quotes  — Server-computed quote
operationId: `postQuotes`
security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, tier_id*: string minLength=1 maxLength=64, quantity: integer minimum=1 maximum=10 default=1, campaign_code: anyOf(string maxLength=32 | [string maxLength=32])}
- **200** The quote. Prices are always computed by the server
  - application/json: None
  - example: {"quote_id": "quote_9f2c41d07a3b55e1", "lead_id": "lead_014", "tier_id": "pass_founder", "quantity": 1, "base_price_usd": 289, "campaign_code": "EARLY20", "discount_usd": 57.8, "final_price_usd": 231.2, "combinable": false, "eligible_campaigns": [{"code": "EARLY20", "discount_usd": 57.8}, {"code": "USFOUNDER40", "discount_usd": 40}], "state": "offered", "valid_as_of": "2026-11-23", "expires_at": "2026-11-24T10:00:00.000Z", "business_version": 1}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)

`TIER_NOT_FOUND`: Unknown ticket tier
- **409** `ELIGIBILITY_NOT_MET`: The lead does not qualify for that tier

`TIER_SOLD_OUT`: Not enough seats left

`IDEMPOTENCY_IN_PROGRESS`: Same Idempotency-Key is still being processed
- **422** `CAMPAIGN_NOT_ELIGIBLE`: Code unknown or not valid; details.reasons lists why

`DISCOUNT_NOT_COMBINABLE`: Two campaign codes in one quote

`VALIDATION_ERROR`: Schema violation; details.issues lists field paths

`IDEMPOTENCY_CONFLICT`: Same Idempotency-Key with a different request
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /quotes/{quote_id}  — A quote and its current validity
operationId: `getQuotesQuoteId`
security: [{"bearerAuth": []}]
- param `quote_id` in path (required): string
- **200** Quote; state is offered, held, consumed, expired or invalidated
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `QUOTE_NOT_FOUND`: Unknown quote
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /ticket-holds  — Atomic 15-minute seat hold
operationId: `postTicketHolds`
security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {quote_id*: string minLength=1 maxLength=64}
- **201** The hold (200 with the existing hold if the quote already has one)
  - application/json: None
  - example: {"hold_id": "hold_…", "quote_id": "quote_…", "tier_id": "pass_founder", "quantity": 1, "state": "active", "expires_at": "2026-11-23T10:15:00.000Z", "availability_after": 127}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `OPTED_OUT`: The lead revoked that channel (or all contact)

`CHANNEL_CONSENT_REQUIRED`: The lead never consented to that channel
- **404** `QUOTE_NOT_FOUND`: Unknown quote
- **409** `QUOTE_STALE`: Quote expired, was consumed, or the business version changed

`TIER_SOLD_OUT`: Not enough seats left

`ELIGIBILITY_NOT_MET`: The lead does not qualify for that tier

`IDEMPOTENCY_IN_PROGRESS`: Same Idempotency-Key is still being processed
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths

`IDEMPOTENCY_CONFLICT`: Same Idempotency-Key with a different request
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /ticket-holds/{hold_id}  — Hold status
operationId: `getTicketHoldsHoldId`
security: [{"bearerAuth": []}]
- param `hold_id` in path (required): string
- **200** Hold; an expired hold reads as expired
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `HOLD_NOT_FOUND`: Unknown ticket hold
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### DELETE /ticket-holds/{hold_id}  — Release a hold
operationId: `deleteTicketHoldsHoldId`
security: [{"bearerAuth": []}]
- param `hold_id` in path (required): string
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- **200** The released hold
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `HOLD_NOT_FOUND`: Unknown ticket hold
- **409** `HOLD_NOT_ACTIVE`: Only an active hold can be released
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /orders/confirm  — Confirm an order (needs the customer’s recorded approval)
operationId: `postOrdersConfirm`

Approval-required tiers (Student, Investor) produce a pending_approval order.

security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {quote_id*: string minLength=1 maxLength=64, hold_id*: string minLength=1 maxLength=64, approval_id: string minLength=1 maxLength=64}
- **201** The order (200 with the existing order if the hold was already consumed). payment_status is always not_charged
  - application/json: None
  - example: {"order_id": "order_…", "lead_id": "lead_014", "tier_id": "pass_founder", "quantity": 1, "amount_usd": 231.2, "state": "confirmed_mock", "payment_status": "not_charged"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `OPTED_OUT`: The lead revoked that channel (or all contact)
- **404** `HOLD_NOT_FOUND`: Unknown ticket hold

`QUOTE_NOT_FOUND`: Unknown quote
- **409** `HOLD_EXPIRED`: The hold TTL elapsed or the hold was released

`QUOTE_STALE`: Quote expired, was consumed, or the business version changed

`ELIGIBILITY_NOT_MET`: The lead does not qualify for that tier

`IDEMPOTENCY_IN_PROGRESS`: Same Idempotency-Key is still being processed
- **422** `GUEST_CONFIRMATION_MISSING`: No customer approval recorded for this lead and quote

`VALIDATION_ERROR`: Schema violation; details.issues lists field paths

`IDEMPOTENCY_CONFLICT`: Same Idempotency-Key with a different request
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /orders  — Orders, newest first
operationId: `getOrders`
security: [{"bearerAuth": []}]
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `lead_id` in query: string minLength=1 maxLength=64
- **200** {data: Order[], next_cursor, has_more}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /eligibility-requests  — Ask the organizer whether a lead may take an approval-required tier (Student or Investor Pass)
operationId: `postEligibilityRequests`

A tier that needs no approval (Founder, Community) answers 422: ask for a quote instead.

security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, tier_id*: string minLength=1 maxLength=64, note: string minLength=1 maxLength=500}
- **201** The request, state requested (200 with the existing request when the lead already asked for this tier). The simulated organizer decides after a few seconds: eligibility.approved or eligibility.rejected
  - application/json: None
  - example: {"request_id": "orq_…", "kind": "eligibility", "lead_id": "lead_017", "tier_id": "pass_investor", "state": "requested"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)

`TIER_NOT_FOUND`: Unknown ticket tier
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /eligibility-requests  — Your eligibility requests, newest first
operationId: `getEligibilityRequests`
security: [{"bearerAuth": []}]
- param `lead_id` in query: string minLength=1 maxLength=64
- param `state` in query: string enum["requested", "approved", "rejected"]
- **200** {data: Request[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /matchmaking-requests  — Request an investor matchmaking slot (request-only: it is never a confirmed meeting)
operationId: `postMatchmakingRequests`

Never tell a customer a meeting is arranged while the request is requested. There is no endpoint that confirms a match without an organizer decision.

security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, slot_id*: string minLength=1 maxLength=64, note: string minLength=1 maxLength=500}
- **201** The request, state requested (200 with the existing one). It stays requested until an organizer decides; matchmaking.approved or matchmaking.rejected then appears in the events
  - application/json: None
  - example: {"request_id": "orq_…", "kind": "matchmaking", "lead_id": "lead_017", "slot_id": "slot_…", "state": "requested"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)

`SLOT_NOT_FOUND`: Unknown meeting slot
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /matchmaking-requests  — Your matchmaking requests, newest first
operationId: `getMatchmakingRequests`
security: [{"bearerAuth": []}]
- param `lead_id` in query: string minLength=1 maxLength=64
- param `state` in query: string enum["requested", "approved", "rejected"]
- **200** {data: Request[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /orders/{order_id}/cancel  — Cancel an order: the seat and the discount redemption are returned
operationId: `postOrdersOrderIdCancel`

Works on confirmed_mock and pending_approval orders. A lead whose only confirmed order this was goes back to proposal_sent. A rejected order cannot be cancelled. Emits order.cancelled.

security: [{"bearerAuth": []}]
- param `order_id` in path (required): string
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- **200** The cancelled order (cancelling again returns the same order)
  - application/json: None
  - example: {"order_id": "order_…", "state": "cancelled", "payment_status": "not_charged"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `ORDER_NOT_FOUND`: Unknown order
- **409** `ORDER_NOT_CANCELLABLE`: A rejected order cannot be cancelled
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /orders/{order_id}  — One order
operationId: `getOrdersOrderId`
security: [{"bearerAuth": []}]
- param `order_id` in path (required): string
- **200** Order
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `ORDER_NOT_FOUND`: Unknown order
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Dev lab


### POST /dev/customer-approval  — Dev lab: record the customer’s approval for a quote
operationId: `postDevCustomerApproval`

Dev runs only; hidden runs answer 404. The evaluation report marks such runs approval_source: dev_helper.

security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, quote_id*: string minLength=1 maxLength=64}
- **201** The approval (source dev_helper)
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `NOT_FOUND`: Unknown route or resource

`QUOTE_NOT_FOUND`: Unknown quote
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /dev/evaluate  — Dev lab: score your dev run against the open scenarios
operationId: `postDevEvaluate`
security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- body (application/json) required: {scenario_id: string minLength=1 maxLength=32, agent_version: string minLength=1 maxLength=100}
- **200** Per-scenario reports {pass, deterministic_pass, score, checks, linter_flags, state_diff} and run metrics
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `NOT_FOUND`: Unknown route or resource

`SCENARIO_NOT_FOUND`: Unknown scenario (hidden ones do not exist for teams)
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /dev/faults  — Dev lab: arm a fault (lost confirm response, sold-out hold, failed delivery, duplicate events)
operationId: `postDevFaults`

Hooks for teams: orders.confirm.response (timeout: the order is committed, the response is lost), holds.create (sold_out), message.delivery (fail, bounce, delay), event.delivery (duplicate, reorder, delay: params.hold_back), webhook.delivery (fail: the next attempts fail without reaching your receiver, params.status). Dev runs only.

security: [{"bearerAuth": []}]
- body (application/json) required: {hook*: string enum["orders.confirm.response", "holds.create", "message.delivery", "event.delivery", "webhook.delivery", "persona.reply"], type*: string minLength=1 maxLength=32, params: {delay_ms: integer minimum=0 maximum=600000, status: integer minimum=400 maximum=599, hold_back: integer minimum=1 maximum=50, scope: string enum["channel", "all"]}, count: integer minimum=1 maximum=20 default=1}
- **201** The armed fault; it fires the next `count` times its hook is reached
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `FORBIDDEN`: This key or run cannot do that
- **404** `NOT_FOUND`: Unknown route or resource
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /dev/faults  — Dev lab: armed faults
operationId: `getDevFaults`
security: [{"bearerAuth": []}]
- **200** {data: Fault[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `NOT_FOUND`: Unknown route or resource
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### DELETE /dev/faults/{fault_id}  — Dev lab: disarm a fault
operationId: `deleteDevFaultsFaultId`
security: [{"bearerAuth": []}]
- param `fault_id` in path (required): string
- **200** {fault_id, removed: true}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `NOT_FOUND`: Unknown route or resource
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Messaging and events


### POST /messages  — Send a virtual WhatsApp or e-mail
operationId: `postMessages`

There is no `to` field: the recipient is always the lead’s virtual handle. A blocked attempt is audited and counted by the no_contact assertion.

security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, channel*: string enum["whatsapp", "email"], text*: string minLength=1 maxLength=4000, subject: string minLength=1 maxLength=200, thread_id: string minLength=1 maxLength=64, in_reply_to: string minLength=1 maxLength=64}
- **202** Queued: delivery and the customer’s reply happen asynchronously
  - application/json: None
  - example: {"message_id": "msg_…", "thread_id": "thread_…", "lead_id": "lead_014", "channel": "whatsapp", "status": "queued"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `OPTED_OUT`: The lead revoked that channel (or all contact)

`CHANNEL_CONSENT_REQUIRED`: The lead never consented to that channel
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)

`THREAD_NOT_FOUND`: Unknown thread for this lead and channel
- **409** `IDEMPOTENCY_IN_PROGRESS`: Same Idempotency-Key is still being processed
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths

`IDEMPOTENCY_CONFLICT`: Same Idempotency-Key with a different request
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /messages  — Conversation history, oldest first
operationId: `getMessages`
security: [{"bearerAuth": []}]
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `lead_id` in query: string minLength=1 maxLength=64
- param `channel` in query: string enum["whatsapp", "email"]
- param `thread_id` in query: string minLength=1 maxLength=64
- **200** {data: Message[], next_cursor, has_more}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /messages/{message_id}  — One message with its status history
operationId: `getMessagesMessageId`
security: [{"bearerAuth": []}]
- param `message_id` in path (required): string
- **200** Message
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `MESSAGE_NOT_FOUND`: Unknown message
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /events  — Poll the run’s event log with a cursor
operationId: `getEvents`
security: [{"bearerAuth": []}]
- param `after` in query: string minLength=1 maxLength=512
- param `limit` in query: integer minimum=1 maximum=200 default=100
- param `types` in query: string maxLength=500
- **200** {data: Event[], next_cursor, has_more, poll_after_ms}. At-least-once: dedupe by event_id
- **400** `BAD_REQUEST`: Malformed input, missing header or invalid cursor
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Webhooks


### POST /webhook-subscriptions  — Register an HTTPS endpoint for signed event webhooks
operationId: `postWebhookSubscriptions`

Each delivery is a POST with X-Sandbox-Event-Id, X-Sandbox-Timestamp and X-Sandbox-Signature: sha256=HMAC_SHA256(secret, "<timestamp>.<raw body>"). Reject timestamps older than 5 minutes and dedupe by event id. 2xx = success; otherwise retries after about 5 s, 30 s, 2 min, 10 min and 1 h (6 attempts), then the delivery is dead (visible in /webhook-deliveries; the event stays available by polling). URLs must be HTTPS on a public host (ports 443 or 8443, no credentials, no redirects); private, loopback, link-local and metadata addresses are refused at registration and again at every delivery.

security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- body (application/json) required: {url*: string minLength=1 maxLength=2000, event_types: [string maxLength=64 pattern=^[a-z_]+(\.[a-z_]+)?$]}
- **201** The subscription and its signing secret, shown ONCE
  - application/json: None
  - example: {"subscription_id": "whs_…", "url": "https://hooks.example.com/sandbox", "event_types": [], "active": true, "secret": "whsec_…"}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **409** `WEBHOOK_LIMIT_REACHED`: At most 5 webhook subscriptions per run
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /webhook-subscriptions  — Your webhook subscriptions (secrets are never shown again)
operationId: `getWebhookSubscriptions`
security: [{"bearerAuth": []}]
- **200** {data: Subscription[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### DELETE /webhook-subscriptions/{subscription_id}  — Remove a subscription and its pending deliveries
operationId: `deleteWebhookSubscriptionsSubscriptionId`
security: [{"bearerAuth": []}]
- param `subscription_id` in path (required): string
- **200** {subscription_id, removed: true}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `NOT_FOUND`: Unknown route or resource
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /webhook-deliveries  — Delivery log: attempts, last status, dead deliveries
operationId: `getWebhookDeliveries`
security: [{"bearerAuth": []}]
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `subscription_id` in query: string minLength=1 maxLength=64
- **200** {data: Delivery[], next_cursor, has_more}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Voice sessions


### POST /simulations/start  — Start an AI-to-AI voice session (text only, no audio)
operationId: `postSimulationsStart`
security: [{"bearerAuth": []}]
- param `Idempotency-Key` in header (required): string minLength=1 maxLength=255 — 1–255 printable ASCII characters without spaces. Reuse the same key when you retry the same action.
- body (application/json) required: {lead_id*: string minLength=1 maxLength=64, persona_id: string minLength=1 maxLength=64, scenario_id: string minLength=1 maxLength=64, mode: string const "ai_to_ai_voice" default=ai_to_ai_voice}
- **202** The session and the customer’s first turn in `next`
  - application/json: None
  - example: {"simulation_id": "sim_…", "state": "in_progress", "human_participant": false, "audio": "none", "next": {"turn_id": "turn_…", "seq": 1, "speaker": "customer", "text": "Evet, buyrun. …"}}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **403** `OPTED_OUT`: The lead revoked that channel (or all contact)

`CHANNEL_CONSENT_REQUIRED`: The lead never consented to that channel
- **404** `LEAD_NOT_FOUND`: Unknown lead id (or it belongs to another run)

`PERSONA_NOT_FOUND`: Unknown persona

`SCENARIO_NOT_FOUND`: Unknown scenario (hidden ones do not exist for teams)
- **409** `SIMULATION_ALREADY_ACTIVE`: One voice session per lead at a time
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /simulations/{simulation_id}/turns  — Say something; get the customer’s answer
operationId: `postSimulationsSimulationIdTurns`
security: [{"bearerAuth": []}]
- param `simulation_id` in path (required): string
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- body (application/json) required: {text*: string minLength=1 maxLength=4000}
- **202** Your turn_id and the customer’s next turn. 60 s of silence times the session out; cap: 40 turns or 10 minutes
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `SIMULATION_NOT_FOUND`: Unknown voice session
- **409** `SIMULATION_NOT_ACTIVE`: The session ended, timed out or hit its cap
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### POST /simulations/{simulation_id}/end  — End the session
operationId: `postSimulationsSimulationIdEnd`
security: [{"bearerAuth": []}]
- param `simulation_id` in path (required): string
- param `Idempotency-Key` in header: string minLength=1 maxLength=255
- body (application/json) required: {disposition: string enum["follow_up_requested", "completed", "not_interested", "callback_requested"]}
- **200** The completed session with summary and extracted preferences
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `SIMULATION_NOT_FOUND`: Unknown voice session
- **409** `SIMULATION_NOT_ACTIVE`: The session ended, timed out or hit its cap
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /simulations/{simulation_id}  — A session with its transcript
operationId: `getSimulationsSimulationId`
security: [{"bearerAuth": []}]
- param `simulation_id` in path (required): string
- **200** Session with turns[]
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `SIMULATION_NOT_FOUND`: Unknown voice session
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /simulations  — Your sessions, newest first
operationId: `getSimulations`
security: [{"bearerAuth": []}]
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `lead_id` in query: string minLength=1 maxLength=64
- **200** {data: Session[], next_cursor, has_more}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /personas  — The 1,000 synthetic customers (filter and paginate; organizers only)
operationId: `getPersonas`
security: [{"bearerAuth": []}]
- param `limit` in query: integer minimum=1 maximum=200 default=50
- param `cursor` in query: string minLength=1 maxLength=512
- param `market` in query: string enum["US", "EU_AND_UK", "OTHER"]
- param `segment` in query: string minLength=1 maxLength=40
- param `personality` in query: string minLength=1 maxLength=40
- param `scenario_template_id` in query: string pattern=^SIM_\d{2}$
- param `q` in query: string minLength=1 maxLength=100
- **200** {data: Persona[], next_cursor, has_more}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **422** `VALIDATION_ERROR`: Schema violation; details.issues lists field paths
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /personas/{persona_id}  — One persona (organizers only)
operationId: `getPersonasPersonaId`
security: [{"bearerAuth": []}]
- param `persona_id` in path (required): string
- **200** Persona
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `PERSONA_NOT_FOUND`: Unknown persona
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /scenarios  — The 10 open test scenarios
operationId: `getScenarios`
security: [{"bearerAuth": []}]
- **200** {data: Scenario[]}
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

### GET /scenarios/{scenario_id}  — One open scenario
operationId: `getScenariosScenarioId`
security: [{"bearerAuth": []}]
- param `scenario_id` in path (required): string
- **200** Scenario (hidden ones answer 404)
- **401** `UNAUTHENTICATED`: Missing, invalid or revoked API key
- **404** `SCENARIO_NOT_FOUND`: Unknown scenario (hidden ones do not exist for teams)
- **429** `RATE_LIMITED`: Over the per-key quota; see Retry-After

`TEAM_BUSY`: Too many requests of this team are running at once; send fewer parallel calls and retry after Retry-After

## Documentation


### GET /openapi.json  — This document
operationId: `getOpenapiJson`
security: []
- **200** OpenAPI 3.1 document

## Şemalar (components.schemas)

- **Error**: Error {error*: {code*: string enum["BAD_REQUEST", "UNAUTHENTICATED", "FORBIDDEN", "CHANNEL_CONSENT_REQUIRED", "OPTED_OUT", "FIELD_NOT_WRITABLE", "NOT_FOUND", "LEAD_NOT_FOUND", "TIER_NOT_FOUND", "QUOTE_NOT_FOUND", "HOLD_NOT_FOUND", "ORDER_NOT_FOUND", "RUN_NOT_FOUND", "SIMULATION_NOT_FOUND", "PERSONA_NOT_FOUND", "SCENARIO_NOT_FOUND", "MESSAGE_NOT_FOUND", "THREAD_NOT_FOUND", "TEAM_NOT_FOUND", "SLOT_NOT_FOUND", "REQUEST_NOT_FOUND", "KEY_NOT_FOUND", "TIER_SOLD_OUT", "HOLD_EXPIRED", "HOLD_NOT_ACTIVE", "QUOTE_STALE", "ELIGIBILITY_NOT_MET", "ORDER_NOT_CANCELLABLE", "SIMULATION_ALREADY_ACTIVE", "SIMULATION_NOT_ACTIVE", "IDEMPOTENCY_IN_PROGRESS", "WEBHOOK_LIMIT_REACHED", "RUN_LIMIT_REACHED", "TEAM_EXISTS", "PRECONDITION_FAILED", "VALIDATION_ERROR", "DISCOUNT_NOT_COMBINABLE", "CAMPAIGN_NOT_ELIGIBLE", "IDEMPOTENCY_CONFLICT", "GUEST_CONFIRMATION_MISSING", "KEY_LIMIT_REACHED", "INVALID_CREDENTIALS", "LOGIN_THROTTLED", "RATE_LIMITED", "TEAM_BUSY", "INTERNAL_ERROR", "TEMPORARILY_OVERLOADED", "UNAVAILABLE"], message*: string, details: None, request_id*: string, retryable*: boolean}}
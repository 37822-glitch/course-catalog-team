# Forma architecture

Forma runs a Next.js web server, one FastAPI process and PostgreSQL 18. A student can browse public lesson titles before signing in. Opening a video, recording progress and loading a private list each require a fresh access decision by the API.

## Requests and storage

```mermaid
flowchart LR
    B[Browser] -->|Pages, actions and same-origin API| W[Next.js 16]
    B -->|Public GET| A[FastAPI]
    B <-->|WebSocket with one-use ticket| A
    W -->|REST and GraphQL with Bearer token| A
    W <-->|Video streams and byte ranges| A
    A --> S[Application services]
    S -->|SQLAlchemy and psycopg| D[(PostgreSQL 18)]
    S -->|Private files| V[(Video volume)]
    S --> I[Course assistant]
    I --> H[Local mock]
    I -. Live mode only .-> O[OpenAI]
```

- A Server Component reads the initial catalog. The browser can request filtered public results directly. FastAPI permits cross-origin reads from configured frontend origins and exposes the total count. It does not use cookies for authentication.
- The web server exchanges a registration or login for a JSON Web Token (JWT) and sets a Secure, HttpOnly, SameSite=Lax session cookie. The server-side [data access layer](../web/lib/dal.ts) checks the viewer through `/me`. Route Handlers forward the token as a Bearer header. Browser JavaScript never receives the token.
- The web proxy redirects guests early and supplies a per-response nonce for the Content Security Policy. Next.js checks the origin of Server Actions against the request host. The [auth actions](../web/app/actions.ts) and mutating Route Handlers also reject absent or foreign origins using `FRONTEND_ORIGIN`. The API checks identity and permissions independently.
- REST and Strawberry GraphQL call shared [services](../api/services.py). PostgreSQL enforces unique pairs and foreign keys during concurrent writes. REST uses Problem Details with field messages on 422. GraphQL returns permission errors at the offending field and expected mutation failures in `userErrors`.
- [Compose](../docker-compose.yml) waits for the database, then [API startup](../api/boot.py) applies Alembic migrations and initializes the catalog. Only mock mode refreshes embeddings at startup, so a provider outage cannot block API readiness. The web container waits for the API health check. Local development persists generated credentials, database files and videos in separate volumes. Production requires explicit credentials and initializes an administrator without demo accounts. Use separate production volumes. [Startup checks](../api/seed_catalog.py) refuse a reused database containing working demo credentials and leave the accounts unchanged.

## Data model

The diagram highlights keys and fields that determine access, publication, search and analytics. [SQLAlchemy models](../api/models.py) and [Alembic revisions](../api/alembic/versions) define the complete schema.

```mermaid
erDiagram
    STUDENTS o|--o| USERS : links
    STUDENTS ||--o{ ENROLLMENTS : makes
    COURSES ||--o{ ENROLLMENTS : receives
    COURSES ||--o{ LESSONS : contains
    STUDENTS ||--o{ LESSON_PROGRESS : records
    LESSONS ||--o{ LESSON_PROGRESS : tracks
    STUDENTS ||--o{ FAVORITES : saves
    COURSES ||--o{ FAVORITES : appears_in
    COURSES ||--o| COURSE_EMBEDDINGS : indexes

    USERS {
        bigint id PK
        text email UK
        text password_hash
        text role
        bigint student_id FK, UK
    }
    STUDENTS {
        bigint id PK
        text name
        text email UK
    }
    COURSES {
        text id PK
        text title
        text level
        boolean is_elective
        int likes
    }
    ENROLLMENTS {
        bigint id PK
        bigint student_id FK
        text course_id FK
        timestamptz enrolled_at
    }
    LESSONS {
        bigint id PK
        text course_id FK
        int position
        int duration_seconds
        boolean is_preview
        text video_key UK
        text video_type
        bigint video_size
    }
    LESSON_PROGRESS {
        bigint student_id PK, FK
        bigint lesson_id PK, FK
        timestamptz completed_at
    }
    FAVORITES {
        bigint student_id PK, FK
        text course_id PK, FK
        timestamptz created_at
    }
    COURSE_EMBEDDINGS {
        text course_id PK, FK
        text model
        text content_hash
        real[] embedding
        timestamptz updated_at
    }
```

A student can have one enrollment per course. An existing enrollment prevents course deletion. Deleting an eligible course cascades to lessons, favorites and its embedding. Completion marks refer to the student and lesson directly, so cancellation hides marks until re-enrollment. Deleting the lesson clears its marks. Only lessons with a video count toward duration and progress. Equal positions sort by lesson ID.

## Access matrix

**Everyone** includes guests. **Signed in** includes students and administrators. **Owner** means the student linked to the authenticated user. **Enrolled** means a student with an active enrollment in that lesson's course. A protected REST route returns 401 for a missing or invalid token and 403 for insufficient rights. The extra features add routes without changing existing permissions.

### REST and WebSocket

| Operation | Access | Success | Other expected outcomes |
| --- | --- | --- | --- |
| `GET /health` | Everyone | 200 | 503 if the database is unavailable |
| `POST /auth/register` | Everyone | 201 | 409 duplicate email, 422 |
| `POST /auth/login` | Everyone | 200 | 401 invalid credentials, 422 malformed form, 429 |
| `GET /me` | Signed in | 200 | Current account only |
| `GET /courses`, `GET /stats/courses` | Everyone | 200 | 422 invalid filters or pagination |
| `GET /courses/{id}` | Everyone | 200 | 404 |
| `POST /courses/{id}/like` | Signed in | 200 | 404 |
| `POST /courses` | Admin | 201 | 409 duplicate slug, 422 |
| `PUT /courses/{id}` | Admin | 200 | 404, 422 |
| `DELETE /courses/{id}` | Admin | 204 | 404, 409 active enrollments |
| `GET /courses/{id}/lessons` | Everyone | 200 | 404 missing course. Admin sees drafts and metadata. |
| `POST /courses/{id}/lessons` | Admin | 201 | 404, 422 |
| `GET /lessons/{id}` | Enrolled or admin, signed in for previews | 200 | 404 missing or hidden draft, 422 |
| `PUT /lessons/{id}`, `DELETE /lessons/{id}` | Admin | 200, 204 | 404, 422 |
| `PUT /lessons/{id}/video` | Admin | 200 | 404, 413 size, 415 format, 422 |
| `GET /lessons/{id}/video` | Same as lesson details | 200, 206 | 404 missing lesson or media, 416 range, 422 |
| `PUT /lessons/{id}/progress` | Enrolled | 200 | 404, 422. Admin cannot mark lessons. |
| `GET /courses/{id}/progress` | Signed in | 200 | 404 missing course. Zero totals without enrollment. |
| `POST /enrollments` | Owner or admin | 201 | 404, 409 already enrolled, 422 |
| `DELETE /enrollments/{id}` | Owner or admin | 204 | 404, 422 |
| `GET /enrollments` | Admin | 200 | 422 |
| `GET /students/{id}`, `GET /students/{id}/enrollments` | Owner or admin | 200 | 404, 422 |
| `POST /students` | Admin | 201 | 409 duplicate email, 422 |
| `GET /search` | Signed in | 200 | 422, 429, 503 |
| `POST /ai/recommend`, `POST /ai/ask` | Signed in | 200 | 422, 429, 502 invalid model output, 503 provider unavailable |
| `POST /ws/ticket` | Signed in | 200 | Single use within 30 seconds |
| `GET /ws` upgrade | Valid ticket and allowed origin | 101 | Invalid handshake refused, close 4429 over capacity, 1008 invalid message |
| `GET /favorites` | Student | 200 | Own list only |
| `PUT /favorites/{courseId}` | Student | 200 | 404 missing course, repeated saves are safe |
| `DELETE /favorites/{courseId}` | Student | 204 | Own list only |
| `GET /courses/{id}/similar` | Everyone | 200 | 404 missing course, 422 invalid limit |
| `GET /admin/analytics` | Admin | 200 | Aggregate counts only |

### GraphQL

| Operation or field at `POST /graphql` | Access |
| --- | --- |
| `courses`, `course`, `Course.enrolledCount`, `Course.lessons`, `Course.lessonsCount`, `Course.durationSeconds` | Everyone. Only published lessons and their public fields. |
| `me`, `likeCourse` | Signed in |
| `students`, `enrollments`, `Course.enrollments` | Admin |
| `student(id)`, `Student.email`, `Student.enrollments`, `Enrollment.student`, `Enrollment.progress`, `enroll` | Owner or admin |
| `Enrollment.course` | Anyone already allowed to read that enrollment |

List limits run from 1 to 100. Depth is capped at 5 and aliases at 10. Unexpected errors are masked. The production API disables introspection and interactive API documentation. File uploads use REST exclusively.

## Decisions and tradeoffs

| Choice | Reason | Alternative considered |
| --- | --- | --- |
| **403 for another student's object** | A signed-in user gets a consistent refusal for another profile, enrollment or cancellation. Missing records use 404. Draft lessons are deliberately invisible to non-admins. | Returning 404 for every ownership refusal would disclose less about existence. The chosen 403 can reveal that an enrollment ID exists. |
| **In-process sign-in window** | A lock protects timestamp queues keyed by normalized email. Five failures within 15 minutes trigger 429 with `Retry-After`. A dummy password hash keeps unknown accounts on the verification path. | A database or Redis counter adds coordination. Two processes would split the current budget and restarts clear it. An email-only budget can lock out a legitimate user. A shared atomic limiter with additional source controls would address both risks. |
| **Ticket for the WebSocket handshake** | The web server exchanges the session for a random 30-second ticket. The API checks Origin and consumes the ticket once. Five concurrent sockets per account are allowed. | A JWT in a URL can appear in logs and remain reusable for the rest of the session. Keep ticket query strings out of logs too. Multiple workers would require shared atomic ticket consumption and capacity checks. |
| **Local broadcast after commit** | One process can send the committed counts directly to connected clients. Messages contain course IDs and public counts. A reconnect refreshes state through REST. | Two registries would miss each other's events. PostgreSQL LISTEN/NOTIFY or Redis pub/sub could fan events out to all workers, each delivering to its own clients. Re-reading state would still cover missed events. |
| **PostgreSQL `real[]` vectors and Python cosine scores** | Exact comparison is inexpensive for the teaching catalog. The stored model, content hash and dimension detect stale vectors. | An indexed pgvector search would avoid loading every current vector into Python at larger scale. It adds an extension and index maintenance. |
| **Private disk and streamed HTTP ranges** | A same-origin Route Handler forwards the request body and the Range header. Authenticated reads can seek without downloading the full file. | A Server Action has a 1 MiB default body limit. The proxy body limit is [configured at 2 MiB](../web/next.config.ts). Uploads bypass that buffer to support the larger API limit. Separate API disks would make some reads fail. Multiple instances would need shared media storage. |
| **Aggregates and request-local DataLoaders** | Independent aggregates keep enrollments from multiplying lesson counts. GraphQL batches progress across all enrollment pairs. | Per-enrollment queries grow with the list. [The checker](../check_all.py) compares one and five enrollments using `X-SQL-Queries`. |
| **SQL analytics over current records** | Indexed enrollment dates and a generated date series include zero days across 30 UTC calendar days. Popularity ranks by likes, then enrollments. Completion counts use retained marks. | A separate event history would preserve canceled enrollments. Here a cancellation removes that enrollment from historical totals. |

### Upload and delivery

1. The administrator creates a draft, then sends raw bytes to `PUT /api/lessons/{id}/video`. The web proxy excludes the API path from its matcher. The handler checks the session and origin before forwarding the stream.
2. FastAPI checks the role and target before reading the body. [Media storage](../api/video.py) counts bytes against `MAX_VIDEO_MB`, checks the MP4 or WebM signature, and renames the temporary file to a generated UUID under `VIDEO_DIR`. Client filenames and media types do not select the destination.
3. The [lesson service](../api/lesson_service.py) locks the lesson, commits the new metadata and then removes the old file. A failed write removes its temporary file. A failed database update removes the replacement. A process crash between disk and database operations can still leave an unreferenced file.
4. Authorized reads return 200 or a single 206 byte range. An unusable range returns 416 with the full size in `Content-Range`. A missing file returns 404. File keys stay private. Multiple ranges and format conversion are outside this implementation.

### Search calibration and model failures

The default mock hashes signed word counts into 1,536 dimensions after stop-word removal and a small English synonym mapping. It indexes title, description and level. These measurements use the [seed catalog](../api/seed_catalog.py) and [mock index](../api/ai_index.py).

| Query | Strongest result | Cosine score |
| --- | --- | ---: |
| `plot graphs` | Data Visualization | 0.4472 |
| `chatbots` | AI & LLM Integration | 0.2357 |
| `forecasting` | Applied Machine Learning | 0.2500 |
| `password safety` | Web Security Essentials | 0.4629 |
| `French pastry` | No match | 0.0000 |

The second result for `password safety` was Real-time Web Apps at 0.1667. Setting `SEARCH_MIN_SCORE=0.12` retained that weaker authentication match and filtered zero scores. These five queries give a starting point. The mock has a finite vocabulary mapping and hash collisions are possible. Recalibrate with representative queries for a live model or changed catalog.

Search ranks stored vectors without a chat call. Similar courses use the selected course's current vector and exclude that course. Catalog answers use up to four qualifying sources. With none, the server returns a fixed answer without a chat call. The live provider receives public course data and the user's text separately from [system instructions](../api/prompts). The official OpenAI client has an 18-second request timeout. The service validates output and permits one retry for malformed output. A per-user window limits the three assistant endpoints to ten combined requests per minute.

A failed indexing request leaves the course saved. Missing or stale vectors are skipped until [reindexing](../api/reindex.py) succeeds. After changing AI mode, model or vector dimensions, run `docker compose exec api python reindex.py` with the new configuration. Live reindexing sends course content to the provider and can incur charges. The checker uses mock mode and cannot establish live-model quality or provider availability.

## Boundaries and dependencies

- The session expires after 15 minutes by default. Signing out removes the cookie. Token refresh, revocation, email verification, password recovery and two-factor sign-in are outside the project.
- Repeated likes increase a counter. There is no one-like-per-student rule.
- One API instance owns the active connections and disk. Videos retain the uploaded format. Signature checks do not prove browser decodability. There is no transcoding, adaptive streaming, CDN or cloud file storage.
- The application has no payments, email delivery, translations or native mobile client. Uploads are limited to lesson videos.
- The backend uses SQLAlchemy and Alembic for schema consistency, Strawberry for typed GraphQL and batching, Pydantic and email-validator for validation, pwdlib for Argon2id, PyJWT for token handling and AnyIO for asynchronous disk access. The frontend uses React and Next.js for server rendering and session handling, Tailwind for styling, shadcn/ui with Base UI for controls, Lucide for icons and Fontsource to serve fonts locally. The checks use HTTPX and websockets to exercise the running system without importing the application.
- Review [pinned backend packages](../api/requirements.txt) and the [frontend lockfile](../web/package-lock.json) after dependency changes. No audit exception is recorded here.

## Presentation and deployment choices

- The visual language pairs Manrope headings and DM Sans body text with an off-white background and violet primary actions. Fonts, a vector illustration and locally rendered geometric covers ship with the client. This keeps the catalog usable when external image or font servers are unavailable. The layout switches from three cards to two, then to one on narrow screens. The first page is server rendered. Filters use public GET requests and read the exposed X-Total-Count header to calculate pagination.
- The student player uses a native video control and an optimistic completion checkbox. The checked state changes immediately, waits for the server and rolls back on error. The percentage comes from confirmed server state. The local sample is an original silent animation of a web request. Its duration is 14 seconds. It is copied to each seeded lesson to support independent replacement and deletion.
- The local Compose project is called forma-courses. Its development-only random credentials live in a named volume shared read-only with the API. The [production overlay](../docker-compose.production.yml) replaces published application ports with a Caddy gateway for automated certificates, streaming and WebSockets. See the [production procedure](DEPLOYMENT.md). Rebuild the web image when changing browser endpoints.

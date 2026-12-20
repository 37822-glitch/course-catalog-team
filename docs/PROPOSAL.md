# Forma project proposal

A visitor should be able to compare courses, a student should be able to return to a lesson, and an administrator should be able to tell which courses students use. The first release adds private favorites, similar courses and enrollment analytics to the video catalog. Each is a basic feature worth one point under FX-01.

## Scope and acceptance

| Feature and reason | Page and permission | REST routes and data | Acceptance check |
| --- | --- | --- | --- |
| Favorites let students save a course before enrolling. | Students use `/favorites`, `/courses` and `/courses/[id]`. | Student only. `GET /favorites` and `PUT` or `DELETE /favorites/{courseId}` use the current student's ID. | Save twice and see one entry. Another student sees none. Removing it clears the saved state. |
| Similar courses help visitors compare alternatives. | Everyone sees suggestions on `/courses/[id]`. | Public `GET /courses/{id}/similar?limit=4` ranks stored vectors. | Exclude the open course, preserve score order and make no model call. Reject a zero limit. |
| Analytics show where learners enroll and finish lessons. | Administrators use `/admin/analytics`. | Admin only. `GET /admin/analytics` groups enrollments and completions in SQL. Index enrollment time. | Plot 30 days, show course counts and rank popular courses and completed lessons. Refuse students with 403. |

Existing route permissions stay unchanged. FX-02 requires loading, empty and error states, migrations and a negative API check for each feature.

## System and data

```mermaid
flowchart LR
    B[Browser] -->|Pages and private requests| W[Next.js]
    W -->|Bearer token and streams| A[FastAPI]
    B -->|Public reads and ticketed WebSocket| A
    A --> D[(PostgreSQL)]
    A --> V[(Video volume)]
    A -. Live mode .-> M[OpenAI]
```

```mermaid
erDiagram
    STUDENTS o|--o| USERS : links
    STUDENTS ||--o{ ENROLLMENTS : makes
    COURSES ||--o{ ENROLLMENTS : receives
    COURSES ||--o{ LESSONS : contains
    STUDENTS ||--o{ LESSON_PROGRESS : records
    LESSONS ||--o{ LESSON_PROGRESS : earns
    STUDENTS ||--o{ FAVORITES : saves
    COURSES ||--o{ FAVORITES : appears_in
    COURSES ||--o| COURSE_EMBEDDINGS : indexes
```

## Delivery plan

The columns assign responsibility by role. In a three-person team, frontend and backend share data and security.

| Week | Frontend | Backend | Data and security | Operations and AI |
| --- | --- | --- | --- | --- |
| 10 | Registration and session | REST and GraphQL access | Identity, ownership, limits | Access matrix and README |
| 11 | Course and upload forms | Admin and upload routes | Lesson schema and file rules | Compose, volumes, continuous integration |
| 12 | Player, progress, live counters | Ranges, completion, tickets | Favorites and embedding migration | Verify checkpoint and persistence |
| 13 | Favorites and recommendations | Favorites and analytics queries | Indexes and aggregate checks | Mock and live recommendations |
| 14 | Similar courses, chart, assistant | Finish extra routes | Review permissions and audits | Search, sourced answers, full checks |
| 15 | Rehearse demonstration | Review failure cases | Review production settings | Deploy and verify persistence |

## Risks

A second API instance would split sockets and local files, so the release uses one process and persistent storage. A provider outage can delay indexing. Keep the course, retry indexing and use mock mode for the local demonstration. Review the [architecture decisions](ARCHITECTURE.md) before changing either boundary.

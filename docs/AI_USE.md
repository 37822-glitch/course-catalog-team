# AI use and verification

OpenAI Codex assisted with a comparison of the three versions of the specification, adapting the Lab 9 code, schema and migrations, REST and GraphQL services, security checks, WebSocket events, video streaming, assistant integration, UI, Docker packaging and documentation. It also helped generate the sample catalog, original geometric artwork and silent sample animation.

Codex helped write the tests and run them against a disposable PostgreSQL stack. Browser checks exercised login across reloads, registration, enrollment, live updates, favorites, seeking, progress, assistant modes and administrator uploads. A failed GraphQL mutation after a database write exposed a loader invalidation problem. A browser test also exposed delayed feedback on the lesson completion control. Regression tests cover both behaviors.

The runtime assistant is separate from the code-generation workflow. Mock mode uses deterministic hashed word vectors, a short synonym list and catalog data. Live mode uses the OpenAI SDK, separate system instructions and structured response validation. Live-mode failure paths were checked without a provider key and with simulated responses. There was no paid completion or live embedding request during implementation.

Team members should verify and be able to explain the code they present. AI work is not evidence of team membership, peer review, a merged pull request or a completed deployment. See [the contribution record](TEAM.md).

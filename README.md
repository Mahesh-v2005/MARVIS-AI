# MARVIS

MARVIS is a local-first personal AI operating environment foundation for controlled coding, research, security, medical-information, and automation workflows.

## Run

Requires Python 3.11+.

```powershell
python server.py
```

Open http://localhost:4173.

The current foundation includes:

- Local API under `/api/v1/`
- Honest system diagnostics for common toolchains
- First-run owner registration and login with PBKDF2 password hashing
- Persistent, one-hour, HttpOnly/SameSite session cookies with logout revocation
- Login throttling after repeated failures
- SQLite-backed audit events and permission states
- Authenticated local AI chat through detected Ollama models
- SQLite-backed conversations and message history
- Authorized code-aware workspace indexing and search
- Bounded repository context shown in Chat responses
- Project plan generation with explicit approval
- Authorized workspace file indexing
- Responsive command-center UI with Coding, Security, Research, and Medical surfaces

On first launch, create an owner password of at least 12 characters. MARVIS stores the derived password hash and local session/audit data under `data/marvis.db`; the database path can be changed with `MARVIS_DB`. Sensitive routes require the owner session. No cloud provider, sandbox, or external scanner is claimed as configured until it is implemented and detected. Each privileged operation belongs behind the permission service, audit event, and a focused test.

The MARVIS Chat surface uses Ollama at `http://127.0.0.1:11434` by default and detects installed models. Set `MARVIS_OLLAMA_URL` for another local endpoint and `MARVIS_MODEL_TIMEOUT` to change the bounded generation timeout. Cloud AI is not enabled by this foundation.

For repository reasoning, open **Coding workspace**, select **Index workspace**, then search by a symbol, filename, or concept. Chat automatically attaches up to five matching source chunks and displays the file/line references it used. Private databases, generated projects, caches, and `.env` files are excluded from indexing.

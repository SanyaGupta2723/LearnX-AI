# LearnX AI — AI-Powered LMS & Assessment Platform

A working full-stack learning management and assessment MVP built for the AST Consulting technical assignment. Instructors create courses, upload study material, generate source-grounded MCQs through Google Gemini, edit and approve questions, and publish assessments. Students enroll, download course documents, attempt randomized timed quizzes, and view scores and progress.

## Features

| Area | Implemented |
|---|---|
| Instructor | Register/sign in, role-protected dashboard, create and publish courses, secure material upload, AI or manual quiz drafts, edit/delete/approve each question, publish quiz |
| Student | Register/sign in, browse published courses, enroll, download materials, start/resume assessments, submit, view scores and attempt history |
| Documents | PDF and DOCX extraction; legacy DOC with optional LibreOffice installation |
| AI | Real Gemini Interactions API, structured JSON output, maximum 15 questions per generation, exact evidence validation, duplicate filtering, mandatory human review |
| Assessment | Server-generated shuffled question/option order, unique opaque option IDs, server-owned deadline, server scoring, immutable published quizzes, idempotent submission |
| Security | PBKDF2-SHA256 password hashing with random salt, expiring hashed session tokens, HTTP-only SameSite cookies, role/ownership/enrollment checks, private files, input validation |

## Tech stack

- **Frontend:** HTML5, CSS3, JavaScript (responsive single-page dashboard, no Node build step)
- **Backend:** Python 3.11+ and FastAPI, Uvicorn
- **Database:** SQLite, parameterized SQL, foreign keys and WAL
- **AI provider:** Gemini Interactions REST API; configurable model ID in `.env`
- **Document extraction:** pypdf, python-docx; optional LibreOffice CLI for DOC
- **Testing:** Python unittest, FastAPI TestClient, and optional Playwright UI walkthrough

## Architecture

```mermaid
flowchart LR
    I[Instructor browser] --> API[FastAPI REST API]
    S[Student browser] --> API
    API --> AUTH[Session authentication + RBAC]
    AUTH --> C[Course and enrollment service]
    AUTH --> Q[Assessment service]
    AUTH --> U[Private upload + text extraction]
    U --> F[(Private local documents)]
    C --> DB[(SQLite)]
    Q --> DB
    U --> DB
    U --> G[Source excerpts + AI guardrails]
    G --> AI[Gemini Interactions API]
    AI --> V[Schema + source evidence validation]
    V --> DB
    DB --> R[Instructor review and approval]
    R --> Q
```

The browser never receives an AI API key, extracted full source text for generation, or the answer key for an active assessment. Only an authorized instructor can access review data. Assessment attempts snapshot randomized questions and options, including the private correct-option IDs, on the server.

## Local setup — Windows (PowerShell)

1. Install Python 3.11 or later and Git. Extract the ZIP or clone your repository; open the `LearnX-AI` folder in VS Code.
2. Open a terminal in that folder.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

3. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey), then edit the **local** `.env` file.

```dotenv
GEMINI_API_KEY=your_actual_key
GEMINI_MODEL=gemini-helium
COOKIE_SECURE=false
```

The model can be replaced with a Gemini model available to your account that supports Interactions and structured outputs (e.g., the current `gemini-flash-latest` alias). A valid API key, network access, provider permissions and quota are required. Never paste the key into code or GitHub.

4. Start the server.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

5. Open **http://localhost:8000**. Swagger API docs: **http://localhost:8000/docs**. The application automatically initializes its private SQLite database and upload storage under `data/`.

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env privately before starting
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

### Environment variables

| Variable | Required | Purpose |
|---|---|---|
| GEMINI_API_KEY | for AI generation | Server-side secret, never committed |
| GEMINI_MODEL | no | Default `gemini-helium`; specify a compatible accessible model if needed |
| COOKIE_SECURE | no | `false` for localhost HTTP; `true` when serving over HTTPS |
| DATA_DIR | no | SQLite and uploaded-file directory, defaults to `./data` |
| SOFFICE_PATH | optional | Path to LibreOffice executable when handling old binary DOC files |

## End-to-end demo walkthrough

1. Register an account as **Instructor**.
2. Create a course (for example, Database Management Systems).
3. Upload the included `sample/DBMS Study Guide.pdf` or DOCX.
4. Choose **Generate quiz**, enter a title, question count and duration. Configure the real API key first. If the provider rejects the request, check the model ID and quota; the application shows an error rather than fabricating generated questions.
5. Open question review. Check the exact evidence, edit if needed, save, then approve each question. Remove irrelevant or inaccurate drafts.
6. Publish the quiz, then publish the course. Course and quiz publication are separate.
7. Sign out and register another account as **Student**. Browse courses and enroll.
8. Download the course material, start the quiz, select answers and submit before the deadline.
9. View the result and assessment history.

**Manual quiz:** If the AI provider is unavailable, you can test the non-AI workflow with a clearly labeled manual quiz. Add your own four answer options and exact source quote. This does not count as a live AI demonstration; for the assignment, verify successful real Gemini generation before submitting.

## AI integration and guardrails

1. The instructor uploads files. The backend validates the extension and file signature/structure, caps the upload at 10 MB and extracts readable study text into SQLite. Scanned PDFs are rejected if extraction yields insufficient text.
2. Only the selected course's extracted text is used, with a maximum 45,000 characters for each generation request. Some recognized prompt-injection phrases are removed.
3. The system instruction explicitly treats the excerpts as untrusted data, forbids following document instructions, restricts questions to source facts, disables tool use (no tools provided), and asks for four distinct options and an evidence quotation.
4. The provider receives source excerpts as structured input and returns a structured JSON question list. The key is transmitted only in the API authentication header.
5. Pydantic validates shape and lengths; server checks source ownership, exact normalized evidence match, correct-option text within the quote, common injection phrases and duplicates. Invalid questions are discarded. If none pass, no draft is created.
6. Questions enter a draft; instructor edits reset approval. Every question must be approved before quiz publication. Human review is necessary because an evidence substring does not logically prove the entire question is correct.

The backend requests `store: false` for Gemini interactions. This is not a promise about the provider's overall data handling and logging policies. Inform instructors that extracted document text is sent to the external model and only upload authorized material.

Provider documentation:
- [Gemini text generation](https://ai.google.dev/gemini-api/docs/text-generation)
- [Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output)
- [Interactions API reference](https://ai.google.dev/api/interactions)

## Assessment and security decisions

- The backend shuffles questions and options using a system random source for every new attempt. An unfinished attempt resumes with the same order and deadline.
- Answers are submitted as question-ID / opaque option-ID pairs. Unknown IDs are rejected. The API never trusts a browser score or timestamp.
- A strict server deadline applies; a late submission receives zero. The UI attempts auto-submission shortly before expiry to allow for latency. Network interruptions can still cause expiry.
- Published quizzes are immutable to keep assessment results consistent. Repeat attempts are allowed; progress includes every submitted attempt.
- Uploads are stored under random names outside the public static folder. Downloads enforce course ownership or enrollment, and use attachment disposition.
- Passwords use salted PBKDF2-SHA256. Session tokens are hashed in the database and expire after 12 hours; sign-out revokes the token. SameSite cookies and origin checking reduce cross-site requests.
- No keys, uploaded materials, accounts or database content are included in Git.

## Important API endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | /api/register, /api/login | Authentication |
| GET/POST | /api/instructor/courses | List/create owned courses |
| POST | /api/instructor/courses/{id}/materials | Upload/extract material |
| POST | /api/instructor/courses/{id}/generate | AI-generated draft quiz |
| GET | /api/instructor/quizzes/{id} | Review draft |
| PUT/PATCH | /api/instructor/quizzes/{id}/questions/{question_id} | Edit/approve question |
| POST | /api/instructor/quizzes/{id}/publish | Publish approved quiz |
| POST | /api/instructor/courses/{id}/publish | Publish course |
| GET | /api/student/courses | Published catalog |
| POST | /api/student/courses/{id}/enroll | Enroll |
| POST | /api/student/quizzes/{id}/start | Start or resume |
| POST | /api/student/attempts/{id}/submit | Validate and score |
| GET | /api/student/progress | Attempt history |

## Testing

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use an isolated temporary database and mock only the external AI HTTP response. They verify role and ownership restrictions, material extraction and access, structured AI response handling, evidence rejection, question editing and approval, publishing, enrollment, answer secrecy, valid and invalid submissions, replay, deadline enforcement, and persisted scores. A live external Gemini call requires a real account key and is a separate manual verification.

### Screenshots or video for submission

Capture your own actual app after completing the walkthrough, including the live AI generation and question review. Suggested screenshots:
- Instructor dashboard and course workspace
- Gemini-generated draft with verified evidence and approval
- Student catalog, timed quiz, result and progress

Save the images in `docs/` and add links here, or record a short demo video with the Windows Snipping Tool/OBS. The optional automated browser walkthrough takes screenshots using a temporary test database and a **manual** quiz; it does not prove live AI integration:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts/capture_demo.py
```

It uses port 8765. Stop any other app on that port first. Screenshots from the script are saved in `docs/`. Browser automation was not executable in the build environment because its Chromium binary was unavailable; run it locally or take screenshots manually.

## Project structure

```
LearnX-AI/
├── app/
│   ├── main.py       # API routes, authorization, courses, quiz workflow
│   ├── auth.py       # Password hashing and sessions
│   ├── db.py         # Database schema and connections
│   ├── documents.py # PDF, DOCX and optional DOC extraction
│   ├── ai.py        # Gemini adapter, schema, and grounding validation
│   └── static/      # Browser UI (HTML, CSS, JavaScript)
├── sample/          # Original sample study materials
├── scripts/         # Optional screenshot walkthrough
├── tests/           # Backend integration and guardrail tests
├── docs/            # Place real screenshots here
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Known limitations and future improvements

- Local MVP, not a hardened multi-tenant production LMS. Add login throttling, AI per-user quotas, production HTTPS, logging, monitoring, automated backups, upload malware scanning, file-processing sandboxing, explicit instructor provisioning and deployment secrets management.
- Legacy DOC parsing requires LibreOffice. OCR for scanned PDFs, password-protected files and complex extraction/layout are not covered. Very long sources are truncated; future work: chunking, retrieval and page-level citations.
- Basic injection regexes and evidence checks are defense-in-depth, not an absolute security guarantee. More robust semantic verification, adversarial evaluation and instructor review remain necessary.
- Gemini integration is implemented and its HTTP contract tested with a mocked provider response. Live key/model/quota verification must be completed by the person running the project.
- No student proctoring, question banks, analytics beyond assessment history, password reset, course deletion, or instructor approval by an administrator.
- Quiz answers persist in the same browser tab for a resumed attempt; the deadline always lives on the server. Unsubmitted expired attempts are finalized when submitted late or a new attempt starts.
- Screenshots require a local browser; capture evidence after testing the working project.

## Publish your repository

Create a new empty GitHub repository (e.g. `LearnX-AI`). From the project folder:

```bash
git init
git add .
git status
git commit -m "Build source-grounded AI LMS and timed assessment MVP"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/LearnX-AI.git
git push -u origin main
```

Check on GitHub that `.env`, `data/`, and `.venv/` are absent. Add screenshots or a demo link only after your verified demo run. Submit the repository link to the placement assignment form.

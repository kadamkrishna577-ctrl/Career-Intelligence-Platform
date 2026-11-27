# Career Guide Platform

A career workspace for a saved résumé analysis. Open the ATS score, skill gaps, résumé studio, interview prep, market intelligence, and career roadmap from the sidebar.

- ATS combines reviewed keyword coverage (60%) and Gemini embedding similarity (40%). The combined estimate appears once both signals are available. The application keeps the keyword score if Gemini embeddings are unavailable.
- Gemini generates practice projects, interview scenarios and feedback, résumé rewrites, and detailed weekly coaching. Review each rewrite before approving it.
- Tavily provides market sources. Gemini can summarize what those sources say. You can read the sources if summarization fails.
- LangGraph runs the relevant research, generation, and fallback steps. PostgreSQL stores account-scoped ATS reports and approved rewrites.

## Start the backend on Windows

Extract the ZIP and open PowerShell in the folder containing **`backend`**, **`frontend`**, and this README. You are in the right place when `Test-Path .\backend\requirements-test.txt` prints `True`. Stop any old FastAPI and Vite processes with Ctrl+C in their own terminals before starting the upgraded copy.

Use the same local PostgreSQL database to see your existing reports. If it already has migrations 001 through 004, apply `backend/sql/005_review_and_report.sql` before restarting the backend. For a fresh database, create `career_intelligence` and apply all five scripts in `backend/sql` in order.

See `START-HERE.md` for the résumé and interview review workflow, final report, and Gemini code locations.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\backend\requirements-test.txt
$env:DATABASE_URL = 'host=localhost port=5432 dbname=career_intelligence user=postgres'
$env:PGPASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'PostgreSQL password' -AsSecureString)).Password
```

In that same terminal, paste the block below. At each prompt, click **Copy** on the provider's key page, then return to PowerShell and press Enter. The key does not need to be pasted into the prompt.

```powershell
$null = Read-Host 'Copy the Gemini key, then press Enter here'
$env:GEMINI_API_KEY = (Get-Clipboard -Raw) -replace '[\s\p{Cc}\p{Cf}]', ''
$null = Read-Host 'Copy the Tavily key, then press Enter here'
$env:TAVILY_API_KEY = (Get-Clipboard -Raw) -replace '[\s\p{Cc}\p{Cf}]', ''
.\.venv\Scripts\python.exe -m backend.check_providers
```

The checker uses synthetic inputs and prints only results or safe error messages. It checks Gemini text generation, Gemini embeddings, and Tavily. If a key is rejected, copy the active key from its provider dashboard. For model access errors, set `GEMINI_MODEL` or `GEMINI_EMBEDDING_MODEL` to a compatible model available to your project. HTTP 429 points to a quota or rate limit. If Gemini remains busy, the market sources and keyword score are still available.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

## Start the frontend

In a second PowerShell window in the extracted project's root:

```powershell
cd .\frontend
npm.cmd ci
npm.cmd run dev
```

Open the local address Vite prints and sign in. For a complete ATS demo, create a new analysis, paste a job description, review the skills, and tick **Use Gemini to compare résumé text with the job description**. Upload a sample PDF with selectable text. This option sends extracted text and the job description to Gemini for the comparison. Saved reports from older versions still show their original keyword score.

Next, open **Interview prep**, generate a question set, and type an answer to get feedback. Open **Résumé studio** to draft and approve a rewrite, then **Career roadmap** to include that wording in Week 1.

## Run with Docker Compose

Compose starts Nginx for the frontend, FastAPI for the backend, and a separate PostgreSQL database. The migration task applies migration 005 before the API starts. A Docker volume keeps the container's accounts and reports separately from your existing Windows PostgreSQL database.

Start Docker Desktop and open PowerShell in this project folder. Set the Gemini and Tavily keys in that same window using the steps above. Choose a password for Docker PostgreSQL, or reuse the password if the Docker volume already exists.

```powershell
$env:CAREER_DB_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Docker database password' -AsSecureString)).Password
docker compose config --quiet
docker compose up --build -d
docker compose ps -a
```

If PowerShell cannot find `docker`, reopen it after starting Docker Desktop. With the standard all-users installation, you can also run `& 'C:\Program Files\Docker\Docker\resources\bin\docker.exe' compose up --build -d`.

Open `http://localhost:8080/ready`, then `http://localhost:8080`. Register a demo account on the first run. The migration service should show **Exited (0)**, while web, API, and database stay up. If startup fails, run `docker compose logs --tail=60 db migrate api web`. Run `docker compose down` to stop the containers and keep their data.

## Verify locally

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
```

To run PostgreSQL integration tests, set `$env:TEST_DATABASE_URL = $env:DATABASE_URL` in the backend terminal with your database settings. Run `npm.cmd run build` and `npm.cmd run lint` in `frontend` to check the client.

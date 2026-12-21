# MERN + ML Service Project

This repository is a clean application scaffold for a React frontend, an Express/TypeScript backend, PostgreSQL managed with Prisma ORM, and an independent Python FastAPI machine-learning service. The project implements the M2 component (Refuse-Tea Prediction and decision support) of a Sri Lankan tea export Decision Support System. Authentication and model training code are not part of this repository.

## Features

### Refuse-tea prediction
- Predicts the refuse tea percentage of a production batch with an XGBoost regression model (19 engineered features).
- Inputs are raw operational values: green leaf input (kg), withering duration (hrs), dryer temperature (°C), machine downtime (hrs), fine-leaf plucking %, relative humidity %, ambient temperature, region, tea grade, season and month.
- Feature engineering lives in one module (`ml-service/app/feature_engineering.py`) shared by every ML endpoint, so predict, explain and what-if always see identical features.
- The model is loaded once at startup and cached in memory to keep per-request latency low.

### Causal rolling weather features
- For each new batch, the backend averages humidity and ambient temperature over the factory's previous 3 batches (strictly earlier dates, so no future data leaks in).
- With fewer than 3 prior batches it averages whatever exists; with none, it sends `null` and the ML service applies a documented historical fallback. The result is flagged by `used_fallback_rolling_features`.

### Explainability and mitigations
- Local SHAP (TreeExplainer) attributions identify the top 5 features driving each prediction, labelled `INCREASES_REFUSE` or `DECREASES_REFUSE`.
- Rule-based, SLTB-aligned mitigation advice is generated for the top refuse-increasing drivers.

### Economic impact (LKR)
- Converts the predicted refuse percentage into revenue loss in Sri Lankan Rupees using indicative Colombo Tea Auction prices per grade (OP, FBOP, BOP, BOPF, PEKOE, DUST).
- Honours the batch's refuse resale status (`DISCARDED` or recovered) to net off resale revenue.
- Two modes: `backtest` (actual total dry tea kg supplied) and `estimated` (empirical green-leaf outturn ratio of 0.223274).
- Prices are illustrative benchmarks, not live market quotes.

### What-if simulator
- Re-predicts a stored batch after changing only four controllable levers: `withering_duration_hrs`, `dryer_temperature_c`, `machine_downtime_hrs` and `plucking_fine_leaf_pct`. Any other override is rejected with HTTP 400.
- Derived (non-linear) features are recomputed automatically.
- Returns baseline vs simulated refuse %, the delta and direction, and the LKR savings.
- Warns when an override falls outside the historical operating range (out-of-distribution warning).
- Every result carries a mandatory disclaimer that it is a model estimate, not a guarantee.

### Batch management and history
- `POST /api/batches` runs the full pipeline (rolling features, predict, explain, economic impact) and stores the batch with all outputs in PostgreSQL.
- `GET /api/batches` is paginated (default 20, max 100) and filterable by `factory_id`, `region`, `source` (`synthetic_seed` or `operator_submitted`) and date range.
- `GET /api/batches/:id` accepts either the UUID or the human-readable `batch_id`.
- `POST /api/batches/:id/whatif` runs the simulator against a stored batch.
- A seed script (`npm run seed` in `backend/`) loads historical batches.

### Web interface
| Route | Page |
| --- | --- |
| `/` | Landing page (features, how it works, benefits, contact) |
| `/batches` | Batch history with filters and pagination |
| `/batches/new` | New batch form with instant prediction result |
| `/batches/:id` | Batch detail: SHAP drivers, mitigations, economic impact and what-if panel |
| `/health` | Frontend and service status |

### Reliability
- The backend returns a clear error when the ML service is unavailable, and its own health check reports the ML service state without failing.
- Helmet and configurable CORS are enabled on the backend and the ML service exposes interactive API docs at `/docs`.

## Architecture

```text
React + Vite frontend -> Express backend -> PostgreSQL (Prisma)
                              |
                              v
                       FastAPI ML service
```

The frontend communicates only with the backend. The backend owns the PostgreSQL and ML-service integrations.

## Technologies

- Frontend: React, Vite, TypeScript, Tailwind CSS, React Router, Axios
- Backend: Node.js, Express, TypeScript, Prisma, PostgreSQL, Helmet, CORS, dotenv, Axios
- ML service: Python 3.11+, FastAPI, Uvicorn, Pydantic, NumPy, Pandas, scikit-learn, Joblib
- Infrastructure: PostgreSQL and Docker Compose

## Structure

```text
frontend/       React client
backend/        Express API
ml-service/     FastAPI scaffold and future training workspace
uploads/        Runtime upload location (kept empty)
```

## Prerequisites

For local development, install Node.js 22+, npm, Python 3.11+, and PostgreSQL. Docker Desktop is optional for the containerized workflow.

## Environment setup

Only example environment files are committed. Copy each example before starting its service:

```powershell
Copy-Item .\frontend\.env.example .\frontend\.env
Copy-Item .\backend\.env.example .\backend\.env
Copy-Item .\ml-service\.env.example .\ml-service\.env
```

The defaults use frontend `5173`, backend `5000`, ML service `8000`, and PostgreSQL at `postgresql://postgres:YOUR_PASSWORD@localhost:5432/project_database`.

## Local development

Start PostgreSQL locally, create `project_database`, set `backend/.env`, and generate the Prisma client:

```powershell
cd backend
npm install
npm run prisma:generate
npm run prisma:migrate -- --name initial
npm run dev
```

```powershell
cd frontend
npm install
npm run dev
```

```powershell
cd ml-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

From the repository root, install the helper dependency and run the services together with `npm run dev`. Individual root scripts are also available: `npm run client`, `npm run server`, and `npm run ml`.

## Docker

Docker is not required for local development. To run the complete stack:

```powershell
docker compose up --build
```

PostgreSQL data is persisted in the `postgres_data` volume. Services use Docker service names for internal communication. Database readiness is checked before the backend starts. Stop the stack with `docker compose down`.

## URLs and health endpoints

| Service | URL | Health endpoint |
| --- | --- | --- |
| Frontend | http://localhost:5173 | Frontend root (`/`) |
| Backend | http://localhost:5000 | `GET /api/health` |
| ML service | http://localhost:8000 | `GET /api/ml/health` |
| PostgreSQL | postgresql://localhost:5432 | Managed by PostgreSQL |

The backend health response reports the ML service as `available` or `unavailable`; a temporary ML-service outage does not make the backend health request fail.

ML service endpoints (available at the root and under the `/api/ml` prefix): `POST /predict`, `POST /explain`, `POST /economic-impact`, `POST /whatif`, and `GET /health`.

## Future ML workflow

The `ml-service/training` directory is reserved for dataset loading, cleaning, feature extraction, preprocessing, train/test splitting, model training, evaluation, model saving, and model versioning. `trained_models/` is intentionally empty except for `.gitkeep`.

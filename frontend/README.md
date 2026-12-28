# RepairFlow AI frontend

React, TypeScript and Vite interface for the existing FastAPI service. The app reads its API base URL from `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8001`.

## Run locally

From this directory:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

The backend must be running separately. Its CORS configuration currently permits the Vite origins `http://localhost:5173` and `http://127.0.0.1:5173`.

## Build

```powershell
npm run build
npm run preview
```

The interface currently includes API-backed dashboard metrics, call queue and text call simulation, tomorrow’s appointments and schedule, customers, technicians, waiting-list slot allocation, human review assignment and workflow resolution, service readiness, and agent execution logs. Call simulation uses the backend workflow endpoints and does not place telephone calls.

No credentials belong in Vite environment variables. Only the public API base URL is configured here.

# Testing and Evidence Report

This report separates current executions from repository artifacts and opt-in checks. Passing tests do not establish provider quality or a successful LangSmith export unless the relevant integration was actually run.

## Current validation

| Check | Result | Evidence |
|---|---|---|
| Backend API smoke suite | **34 passed in 4.95s** | Reran `tests/test_api_smoke.py` against the configured API using read-only GET requests. Command: `backend/.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider tests\test_api_smoke.py -q` from `backend`. |
| JSONL syntax and record count | **Passed** | Parsed every line; exactly 10 unique records; all ten required scenarios present; each record has `synthetic: true`, turns, intent and outcome. |
| Backend import smoke check | **Passed** | `backend/.venv/Scripts/python.exe -B -c "from app.main import app; print('backend import ok:', app.title)"` printed `backend import ok: RepairFlow AI`. No server or model was started. |
| Frontend production build | **Passed** | `npm.cmd run build` ran `tsc -b && vite build`; Vite transformed 1,585 modules and wrote the production bundle. |
| Documentation relative links | **Passed** | Checked local Markdown links in README and all six documentation files; no missing local targets. |
| Documented command targets | **Manually checked** | Referenced manifests, environment templates and scripts exist. The documented backend venv is a setup output and must be created by the installation command. |

The first in-sandbox pytest attempt failed before collection because pytest could not create temporary capture files. The approved retry outside that read-only sandbox completed and produced the result above. This is an environment permission detail, not an application test failure.

## Existing repository evidence

`docs/evidence/backend_test_results.txt` contains an earlier API smoke report of 34 passing cases. The current rerun independently passed the same suite. The suite checks endpoint responses, readiness, dashboard consistency, audit pagination/session reads, escalation state, not-found handling and invalid inputs. It does not execute mutating call or human-resolution operations.

The suite is an HTTP smoke suite against `REPAIRFLOW_TEST_URL` when set, otherwise `http://127.0.0.1:8001`. It reads existing service and audit data; it does not seed, reset, or delete records.

## Not run

- The full backend test directory was not run. Some test modules connect to configured PostgreSQL/MongoDB, create persistent test fixtures or exercise external provider integrations; running the whole suite against a database with historical records is not assumed safe.
- LangSmith smoke and successful/expected-failure trace harnesses were not run. They require enabled tracing and a valid external credential. There is no retained trace URL or execution output proving a submitted trace.
- No live voice/telephony test was run; Call Studio is a text simulation.
- No database reset, historical-data cleanup, checkpoint reset, or test fixture mutation was performed.

## Coverage boundary

The suite demonstrates API contract behavior against the configured runtime. It does not prove all graph edge cases, Gemini response quality, Qdrant relevance, race behavior under load, or real telephony. The ten JSONL examples are labelled synthetic and are not evaluated model outputs.

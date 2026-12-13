# Technical debt backlog

Issues found while working on something else. Each was left alone because it did not block that
task. Newest first. Remove an entry when it is fixed.

| Found | Area | Issue | Impact | Suggested fix |
| --- | --- | --- | --- | --- |
| 2026-12-13 | Frontend sync / live coach | A signed-in caregiver's local-only profile gets its server child created by `sync()` partway through a visit. `LiveCoach` keys `Session` on `childId`, so the screen remounts and the default words are swapped for the server plan under the child's finger. | UX: happens once, on the first online visit after setup. Tiles are meant to stay in place. | Hold `Session` until the first sync settles (with a timeout fallback for offline), or keep the word list stable across the remount. |
| 2026-12-13 | Observability | Telemetry carries `service.version=0.1.0` and `deployment.environment` but no commit SHA. | Can't tie a trace to the exact revision that produced it. | Set `service.version` (or `vcs.revision`) from `git rev-parse --short HEAD` at build/start. |
| 2026-12-13 | Observability | Tempo kept traces for a shorter time than Loki: two 500s from 2026-12-13 01:54 UTC were in Loki but their traces were already gone from Tempo hours later. | Trace correlation fails for anything older than a few hours. | Align Tempo retention with Loki in `backend/Grafana/docker-compose.yml`. |
| 2026-12-13 | Frontend dev | Next dev forwards a hydration-mismatch warning caused by a browser extension (`bis_skin_checked`) on `/child`. | Dev-only console noise (14 entries in 7 days). | None needed. If it bothers you, test in a profile without extensions. |
| 2026-12-13 | Backend | `app/core/telemetry.py` imports deprecated OTel modules (`opentelemetry._logs`, `..._log_exporter`). | They will break on a future OTel upgrade. | Switch to `opentelemetry.logs` and `...http.log_exporter`. |
| 2026-12-13 | Backend | `ruff format --check` fails on existing code in `app/services/speech_practice_service.py` (`_valid_history_entry`, attempt dedupe block). | Style drift. Not enforced in CI. | Run `ruff format` on the file in its own commit. |

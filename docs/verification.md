# Verification — Project 016

Observed with Python 3.12 and the pinned project-local environment. Evidence recorded at 2026-12-02T07:04:31.558326+00:00.

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 49 passed |
| Statement coverage | 448/499 = 89.78% |
| Branch coverage | 80/104 = 76.92% |
| Combined coverage | 87.56% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Tests verify exact inclusive now and 30-day horizon boundaries, UTC offset normalization, operating-hour/alignment rules, clipped availability and occupied flags, cancellation idempotence and rebooking, independent resources/adjacent slots, synchronized same-slot reservations (201 and 409), booking/cancellation rollback, filtered pagination and restart persistence.


Actual clean installed-wheel HTTP demo verified a fictional resource, a +03:00 input normalized to a 09:00 UTC slot, duplicate-slot rejection (409), repeated cancellation preserving its timestamp, rebooking with a new ID, combined resource/active filtering, invalid 17:00 and misaligned 09:15 slots (422), and missing appointment (404). Installed assertions checked all 16 initial slots and availability changes across booking/cancellation.

The [actual installed HTTP transcript](demo.txt) and rendered image use synthetic data.
Tests and demonstrations use only in-process or owned loopback services. Dependency
installation and vulnerability auditing are separate network-enabled development steps.
The reproducible quality commands are in README and `.github/workflows/ci.yml`.

Coverage measures in-process execution. Installed subprocess paths are verified
separately and are not added to the percentages. Uncovered defensive/error paths
remain visible in the generated coverage report; no arbitrary target was imposed.
Starlette emits an observed deprecation warning for its HTTPX-based TestClient
compatibility; the pinned supported combination passes and the warning is not
suppressed. Dependency versions are pinned, not hash locked. Audit results describe
known advisories at execution time and do not guarantee future vulnerability absence.

Public release, matching CI and consolidated portfolio/index evidence are recorded
in [project-report.md](project-report.md). Personal documentation review, code
walkthrough and the reserved independent challenge remain pending.

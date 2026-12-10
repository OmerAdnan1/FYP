"""The web app has a message for every Job error code the API can store (R3-11).

A new code in the API without a message in `web/lib/jobs.ts` would show users only "The
job failed.", so this test reads both sides and fails when they drift apart.
"""

import re

from app.config import REPO_ROOT

API = REPO_ROOT / "api" / "app"
WEB_JOBS = REPO_ROOT / "web" / "lib" / "jobs.ts"

# Every way a literal code reaches Job.error_code.
_CODE_SOURCES = [
    re.compile(r'JobError\(\s*"([a-z_]+)"'),
    re.compile(r'RenderFailed\(\s*"([a-z_]+)"'),
    re.compile(r'error_code="([a-z_]+)"'),
    re.compile(r'_failed\(job, "([a-z_]+)"'),
    # The meeting import Job stores Fireflies' codes as they are.
    re.compile(r'FirefliesError\(\s*"([a-z_]+)"'),
    # Generate's missing modules (app/generation/sources.py) reach JobError as error.code.
    re.compile(r'SourceUnavailable\(\s*"([a-z_]+)"'),
]
# ...and the transcript checks' codes. Upload's own refusals answer the request directly and
# never reach a Job, so only checks.py is read for these.
_TRANSCRIPT_CHECKS = API / "meetings" / "checks.py"
_TRANSCRIPT_REFUSED = re.compile(r'TranscriptRefused\(\s*"([a-z_]+)"')


def api_codes() -> set[str]:
    codes = set()
    for path in API.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for pattern in _CODE_SOURCES:
            codes.update(pattern.findall(text))
    codes.update(_TRANSCRIPT_REFUSED.findall(_TRANSCRIPT_CHECKS.read_text(encoding="utf-8")))
    return codes


def web_codes() -> set[str]:
    return set(re.findall(r'case "([a-z_]+)":', WEB_JOBS.read_text(encoding="utf-8")))


def test_the_api_codes_are_found():
    # Guards the patterns above: if they stop matching, the next test would pass vacuously.
    assert {
        "render_failed",
        "render_timeout",
        "format_check_failed",
        "worker_lost",
        "head_moved",
        "memory_unavailable",
    } <= api_codes()


def test_every_api_error_code_has_a_message_in_the_web_app():
    missing = api_codes() - web_codes()

    assert missing == set(), f"add these codes to jobErrorMessage in web/lib/jobs.ts: {missing}"

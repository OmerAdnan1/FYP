"""The worker: runs due Jobs one at a time. Start it next to the API:

cd api && uv run python -m app.jobs.worker
"""

import logging
import time

from app.config import get_settings
from app.db import SessionLocal
from app.export.service import JOB_KIND as RENDER
from app.export.service import run_render_job
from app.generation.service import JOB_KIND as GENERATE
from app.generation.service import run_generate_job
from app.jobs.service import Handler, run_one
from app.meetings.jobs import JOB_KIND as MEETING_IMPORT
from app.meetings.jobs import run_import_job
from app.requirements.sections import JOB_KIND as EXTRACT_SECTION
from app.requirements.sections import run_include
from app.requirements.service import JOB_KIND as EXTRACT
from app.requirements.service import run_extract
from app.suggestions.service import JOB_KIND as SUGGEST
from app.suggestions.service import run_suggest_job

POLL_SECONDS = 2

# kind → handler. Each module adds its Jobs here (render, generate, …).
HANDLERS: dict[str, Handler] = {
    EXTRACT: run_extract,
    EXTRACT_SECTION: run_include,
    RENDER: run_render_job,
    GENERATE: run_generate_job,
    SUGGEST: run_suggest_job,
    MEETING_IMPORT: run_import_job,
}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger = logging.getLogger(__name__)
    logger.info("worker started: %s", ", ".join(sorted(HANDLERS)) or "-")
    if get_settings().use_real_model:
        logger.warning(
            "USE_REAL_MODEL is on: model calls are billed, and the fake claim checker marks "
            "cited claims Supported without a real check. Local testing only."
        )
    while True:
        with SessionLocal() as db:
            ran = run_one(db, HANDLERS)
        if ran is None:
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

"""Remember what the model read on each scanned RFP page (M6 ticket #46).

Reading a page with the model costs money, and the same RFP is read again when an author
forces a skipped section in or a prompt changes. The answer is kept on disk next to the
stored RFP, in the organization's own folder, keyed by the exact prompt and page image.
"""

from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel

from quorum_engine.llm import VisionLLM


class CachedVision:
    def __init__(self, model: VisionLLM, folder: Path):
        self.model = model
        self.folder = folder

    def complete_json_with_images[T: BaseModel](
        self, system: str, user: str, images: list[bytes], schema: type[T]
    ) -> T:
        key = sha256()
        for part in (schema.__name__.encode(), system.encode(), user.encode(), *images):
            # The length first, so two different splits of the same bytes never collide.
            key.update(len(part).to_bytes(8, "big") + part)
        path = self.folder / f"{key.hexdigest()}.json"
        if path.exists():
            return schema.model_validate_json(path.read_text(encoding="utf-8"))
        answer = self.model.complete_json_with_images(system, user, images, schema)
        self.folder.mkdir(parents=True, exist_ok=True)
        path.write_text(answer.model_dump_json(), encoding="utf-8")
        return answer

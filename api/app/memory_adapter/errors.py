class MemoryUnavailable(Exception):
    def __init__(self) -> None:
        super().__init__("memory_unavailable")


class Unsupported(Exception):
    def __init__(self) -> None:
        super().__init__("page_images_unsupported")

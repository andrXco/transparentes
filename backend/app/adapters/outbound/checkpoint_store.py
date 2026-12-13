import os
from pathlib import Path
from tempfile import NamedTemporaryFile


class LocalCheckpointStore:
    def save(self, destination: str, manifest: bytes) -> None:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(manifest)
                handle.flush()
                os.fsync(handle.fileno())
            # Linking publishes the completed file atomically and refuses to replace an existing file.
            os.link(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def read(self, source: str) -> bytes:
        return Path(source).read_bytes()

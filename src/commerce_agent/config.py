from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv

os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    mode: str = "live"
    model: str = "deepseek-chat"
    base_url: str = "https://api.deepseek.com"
    api_key: str = ""
    max_model_calls: int = 6
    max_queries: int = 6
    max_repairs: int = 2
    task_seconds: float = 180.0
    query_seconds: float = 3.0
    max_rows: int = 200

    @property
    def warehouse(self) -> Path:
        return self.data_dir / "warehouse.sqlite"

    @classmethod
    def load(cls):
        load_dotenv(ROOT / ".env", override=False)
        path = Path(os.getenv("COMMERCE_DATA_DIR", str(ROOT / "data")))
        if not path.is_absolute():
            path = ROOT / path
        return cls(
            data_dir=path.resolve(), mode=os.getenv("COMMERCE_MODE", "live"),
            model=os.getenv("LLM_MODEL", "deepseek-chat"),
            base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com"),
            api_key=os.getenv("LLM_API_KEY", ""),
        )


def source_hash():
    import hashlib
    digest = hashlib.sha256()
    for path in sorted((ROOT / "src" / "commerce_agent").glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()

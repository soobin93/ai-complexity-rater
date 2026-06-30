from pathlib import Path

from dotenv import load_dotenv


def load_local_env() -> None:
    load_dotenv(dotenv_path=repo_root() / ".env", override=False)


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]

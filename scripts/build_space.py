"""Assemble the files a Hugging Face Space needs into a folder (usually your Space's clone).

    git clone https://huggingface.co/spaces/<you>/agent-nexus ../agent-nexus-space
    python -m scripts.build_space ../agent-nexus-space
    cd ../agent-nexus-space && git add -A && git commit -m "Deploy" && git push

The Space gets ``Dockerfile.space`` as its ``Dockerfile`` and ``deploy/huggingface/README.md``
(the Space's settings card) as its ``README.md``. Local data, secrets and build output are
never copied.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COPY = ["backend", "scripts", "sample_docs", "frontend", "deploy", "pyproject.toml",
        ".dockerignore", ".gitattributes"]
SKIP = shutil.ignore_patterns(
    "__pycache__", "*.pyc", "node_modules", "dist", "tsconfig.tsbuildinfo", ".pytest_cache",
    "tests", "*.db", ".env", ".env.*",
)
KEEP = {".git", ".gitattributes"}  # never delete the Space's own git data


def _check_target(target: Path) -> None:
    """Contents get replaced, so only accept an empty folder or a separate git clone."""
    if target == ROOT or target in ROOT.parents or ROOT in target.parents:
        raise SystemExit("Target must be outside this project (e.g. ../agent-nexus-space)")
    if target.exists() and any(target.iterdir()) and not (target / ".git").is_dir():
        raise SystemExit(f"{target} is not empty and not a git clone; refusing to overwrite it")


def build(target: Path) -> None:
    _check_target(target)
    target.mkdir(parents=True, exist_ok=True)
    for item in target.iterdir():  # replace previous contents, keep the git repo
        if item.name in KEEP:
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()

    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, target / name, ignore=SKIP)
        elif src.exists():
            shutil.copy2(src, target / name)
    shutil.copy2(ROOT / "Dockerfile.space", target / "Dockerfile")
    shutil.copy2(ROOT / "deploy" / "huggingface" / "README.md", target / "README.md")

    leaked = [p for p in target.rglob("*") if p.name == ".env" or p.suffix == ".db"]
    if leaked:
        raise SystemExit(f"Refusing: secrets or databases were copied: {leaked}")
    print(f"Space files ready in {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", type=Path, help="folder to fill (your Space's git clone)")
    build(parser.parse_args().target.resolve())

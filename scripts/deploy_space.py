"""Deploy (or update) the Hugging Face Space in one command.

    python -m scripts.deploy_space <hf-username>/<space-name>

Clones the Space next to this project (first time only), copies in the deployable files
(see build_space.py) and pushes. Git asks for your Hugging Face login the first time:
use your username and an access token with *write* permission as the password
(https://huggingface.co/settings/tokens).
"""

from __future__ import annotations

import argparse
import subprocess
import sys

from scripts.build_space import ROOT, build


def git(*args: str, cwd=None) -> None:
    print("+ git", " ".join(args))
    subprocess.run(["git", *args], cwd=cwd, check=True)


def main(space: str) -> None:
    if space.count("/") != 1:
        sys.exit("Give the Space as <hf-username>/<space-name>, e.g. akash/agent-nexus")
    target = ROOT.parent / f"{space.split('/')[1]}-space"
    url = f"https://huggingface.co/spaces/{space}"

    if not (target / ".git").is_dir():
        git("clone", url, str(target))
    else:
        git("pull", "--rebase", cwd=target)

    build(target)
    git("add", "-A", cwd=target)
    changed = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=target).returncode
    if not changed:
        print("Nothing changed since the last deploy.")
        return
    git("commit", "-m", "Deploy Agent Nexus", cwd=target)
    git("push", cwd=target)
    print(f"\nPushed. The build takes ~10 minutes: {url} (Logs tab shows progress)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Deploy Agent Nexus to a Hugging Face Space")
    parser.add_argument("space", help="<hf-username>/<space-name>")
    main(parser.parse_args().space)

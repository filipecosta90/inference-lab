"""Verify locked source identities online without downloading model weights."""

import hashlib
import json
from pathlib import Path
import urllib.request


ROOT = Path(__file__).resolve().parents[1]


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "inference-lab-source-verifier"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def main():
    lock = json.loads((ROOT / "sources.lock.json").read_text())
    sources = {"upstream": lock["upstream"], **lock["kernel_candidates"], **lock.get("research_guides", {})}
    for name, source in sources.items():
        repo = source["url"].removeprefix("https://github.com/").removesuffix(".git")
        data = json.loads(fetch(f"https://api.github.com/repos/{repo}/commits/{source['revision']}"))
        if data["sha"] != source["revision"]:
            raise SystemExit(f"Revision mismatch: {name}")
        print(f"Verified {name}: {source['revision']}")
    model = lock["model"]
    data = json.loads(fetch(f"https://huggingface.co/api/models/{model['id']}/revision/{model['revision']}"))
    if data["sha"] != model["revision"]:
        raise SystemExit("Model revision mismatch")
    config = fetch(f"{model['url']}/resolve/{model['revision']}/config.json")
    if hashlib.sha256(config).hexdigest() != model["config_sha256"]:
        raise SystemExit("Model config checksum mismatch")
    print(f"Verified model revision and config.json: {model['revision']}; weights not downloaded")


if __name__ == "__main__":
    main()

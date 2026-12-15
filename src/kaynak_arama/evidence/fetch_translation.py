"""Explicit opt-in download of the pinned en translation assets. No text is transmitted."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen


def download(directory, *, offline=False):
    spec = json.loads(Path(__file__).with_name("translation.json").read_text())
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in spec["sha256"].items():
        target = directory / name
        if target.exists() or target.is_symlink():
            if target.is_symlink() or sha256(target.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Unexpected existing file: {name}")
            continue
        if offline:
            raise ValueError(f"Missing offline translation file: {name}")
        url = f"https://huggingface.co/{spec['model']}/resolve/{spec['revision']}/{name}"
        with tempfile.TemporaryDirectory(dir=directory) as temp:
            file = Path(temp) / "download"
            digest = sha256()
            with urlopen(url, timeout=180) as stream, file.open("xb") as output:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
                    output.write(block)
            if digest.hexdigest() != expected:
                raise ValueError(f"SHA256 mismatch: {name}")
            target.hardlink_to(file)



if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    download(parser.parse_args().directory)

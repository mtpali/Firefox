"""Round-trip every touched file in scratch without modifying the source tree."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess
import sys


def verify(tree):
    patches = sorted(Path(__file__).resolve().with_name("patches").glob("*.patch"))
    touched = {line.split(" b/", 1)[1] for patch in patches for line in patch.read_text().splitlines()
               if line.startswith("diff --git ")}
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        for name in touched:
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(name)
            if (tree / name).exists():
                (scratch / name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(tree / name, scratch / name)
        for reverse in (True, False):
            for patch in reversed(patches) if reverse else patches:
                args = ["git", "apply"] + (["-R"] if reverse else [])
                subprocess.run([*args, "--check", patch], cwd=scratch, check=True)
                subprocess.run([*args, patch], cwd=scratch, check=True)
        for name in touched:
            src, dst = tree / name, scratch / name
            if src.exists() != dst.exists() or (src.exists() and src.read_bytes() != dst.read_bytes()):
                raise ValueError("Mismatch in " + name)
        print(len(patches), "patches round-tripped across", len(touched), "files")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve())

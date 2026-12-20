"""Include a locally built frontend in wheel/sdist, without committing generated assets."""

import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / "frontend" / "dist"
target = root / "src" / "ueos" / "web"
if not (source / "index.html").exists():
    raise SystemExit("Run npm run build in frontend first")
if not (source / "assets" / "THIRD_PARTY_NOTICES.md").is_file():
    raise SystemExit("Rebuild the frontend with third-party notices before packaging")
# Refuse to take ownership of an existing directory, including user files.
target.mkdir(parents=True, exist_ok=False)
try:
    shutil.copytree(source, target, dirs_exist_ok=True)
    shutil.copyfile(root / "frontend/public/REACT_THREE_FIBER_LICENSE.txt", target / "REACT_THREE_FIBER_LICENSE.txt")
    subprocess.run([sys.executable, "-m", "build", "--no-isolation"], cwd=root, check=True)
finally:
    # Only remove the generated web directory under this repository.
    assert target.resolve().parent == root.resolve() / "src" / "ueos"
    shutil.rmtree(target)

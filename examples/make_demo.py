"""Create synthetic filename fixtures; these files are not installable wheels."""

from pathlib import Path

folder = Path("demo-wheelhouse")
folder.mkdir(exist_ok=True)
for name in (
    "sample_renderer-1.0-cp312-cp312-win_amd64.whl",
    "sample_config-2.1-py3-none-any.whl",
):
    (folder / name).touch(exist_ok=True)

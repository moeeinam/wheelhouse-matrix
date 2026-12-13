# Wheelhouse Matrix

Check whether a local Python wheelhouse contains filename-level matches for the same
pinned package list across several environments. Capture tags on each real deployment
interpreter, then compare the snapshots from a single machine. This is for preflighting
an offline bundle before shipping it, not for troubleshooting an individual pip error.

## Install

Requires Python 3.10+ and PyPA `packaging`. After installation the commands use no network
and never load, extract, build or install the files being inspected.

PowerShell:

```powershell
py -3.12 -m pip install .
py -3.12 -m wheelhouse_matrix.cli capture windows-cp312 |
    Set-Content -Encoding utf8 windows.json
```

Ubuntu shell:

```sh
python3 -m pip install .
python3 -m wheelhouse_matrix.cli capture ubuntu-cp312 > ubuntu.json
```

On managed Ubuntu, use an activated virtual environment instead of installing into
system Python. Run the capture inside the actual target environment rather than
assuming a matching OS label implies the same tags. Keep one exact `NAME==VERSION`
per line. Blank lines and comments are accepted; use a resolved pin set if
transitive packages matter.

```text
wheelhouse-matrix check ./wheelhouse --pins pins.txt --target windows.json --target ubuntu.json
```

Use `--json` for schema 1 output with stable statuses. Exit codes: **0** all pairs
covered, **1** one or more missing versions or incompatible tags, **2** input error.
Each row matches a complete Python/ABI/platform tuple. If several files match, the
reported filename is a reproducible example, not pip's selected build; the most
preferred target tag is used, then the filename breaks ties.

## Reproduce a missing Linux wheel

```text
python examples/make_demo.py
wheelhouse-matrix check demo-wheelhouse --pins examples/requirements.txt --target examples/windows.json --target examples/linux.json
```

The example shows the universal configuration package covered for both targets, and
`sample-renderer` covered on `fixture-win` but `incompatible_tags` on
`fixture-linux` (exit 1). The demo makes empty files with synthetic filenames:
they are never installable. The snapshots are deliberately small fixtures, not
results collected from actual machines.

## What this does not prove

A filename match is necessary, not sufficient, for a working installation. Archive
integrity, signatures, dependencies, `Requires-Python`, runtime libraries, and
package import are not checked. The tool does not read candidate wheel contents,
fetch an index, resolve dependencies, accept marker expressions or auto-correct
filenames. It scans the top-level directory only and ignores symlinks. Do actual
offline install and smoke tests on each deployment target before shipping.

## Verify

```text
python -m unittest discover -s tests -v
```

See [TESTED.md](TESTED.md) for what actually ran and the GitHub Actions workflow for
the configured host matrix. No artifacts are retained by the workflow.

References: [PyPA platform tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/),
[PyPA wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/),
[pip download target flags](https://pip.pypa.io/en/stable/cli/pip_download/).

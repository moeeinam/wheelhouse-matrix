# Verification — v0.1.0

- Debian 13 x86-64 isolated cloud sandbox, CPython 3.12.16: built the wheel,
  installed it into a fresh isolated virtual environment without contacting an
  index, and checked dependency consistency.
- Ruff 0.14.14 lint and format checks passed; all 13 CLI tests passed.
- From outside the source tree, verified the installed console command and
  the two-target demo: three covered pairs, one incompatible, exit 1.
- In the same fixture, checking only the Windows target returned exit 0.
  A Windows tag fixture does not establish a native Windows execution.
- GitHub Actions supplies the separate Ubuntu 24.04 / Windows Server 2022
  evidence. Check the linked run status for the commit being inspected.
- Tests use synthetic filenames and do not install candidate packages.

# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

## [0.0.8] - 2026-12-31

**A quality gate on Dependency Security now fails if the scan cannot run**, for example in offline CI.
Released together with the Java edition 0.9.0.

### Added
- Reports list source files that could not be parsed, with line and reason, instead of silently
  leaving them out of the score. JSON has `source_files`; SARIF has tool notifications.

### Changed
- A dependency scan that fails, for example offline, no longer gets a perfect score. Dependency
  Security has the status `unavailable` and is left out of the score, and a quality gate on it fails.
  If other dependencies are known to be vulnerable, the metric is still scored, with a warning.
- A codebase in which no file can be parsed scores 0.0.

### Fixed
- Dependency Security ignores dependency files in virtual environments and build output.
- Reports warn when a dependency scan failed in part.
- The `badge` command warns about incomplete analyses.

## [0.0.7] - 2026-12-31

**Scores change for most code, mostly upward. Review `--min-score` and quality gate thresholds when
upgrading.** Released together with the Java edition 0.8.0, which uses the same scoring.

### Added
- Architecture analysis: dependency cycles and propagation cost for modules and packages, in terminal
  and JSON output. Informational only; it does not affect the score.
- Built-in detector for production code smells (long method, long parameter list, god class, deep
  inheritance, high coupling). Code Smell Density previously needed PyExamine, which is not a
  dependency, and otherwise found no production smells at all.
- `mfcqi-py quality-gate` command, matching the Java edition
- Cross-language parity fixtures shared with mfcqi-java

### Changed
- The score now uses the metric weights, as `docs/research.md` describes. They were defined but ignored, so
  every metric counted equally.
- LCOM counts methods that share nothing with the rest of their class; such classes used to get a
  perfect score. Direct calls relate methods, and accessors, constants, static methods, and test
  cases are left out. Small classes no longer dilute incohesive ones.
- MHF is measured over all classes together instead of taking the best class. Hiding nothing scores
  0.7 instead of 0.0, and 8% private methods is enough for 1.0.
- RFC is the average over all classes, weighted by each class's size, instead of the largest class
  alone. One large class no longer sets the score, and tiny classes cannot hide a god class.
- Coupling (CBO) no longer counts builtins and standard-library imports, matching the Java edition

### Fixed
- RFC counts `async` methods
- Scores no longer depend on parent directory names: a project under `build/` scored 0.0, one under
  `test*/` skipped cognitive complexity, and `test_*/` disabled secret detection
- Secret detection skips `.venv`, build output, `.git` and IDE files. `analyze .` on a project with a
  virtual environment took minutes and could report other packages' strings as secrets. Hidden files
  such as `.env` are still scanned

## [0.0.6] - 2026-07-01

### Breaking Changes
- Rename the installed CLI from `mfcqi` to `mfcqi-py`
- Move the project to `integrallis/mfcqi-python`

### Added
- Add bounded parallel metric evaluation via `--parallelism` or `MFCQI_PARALLELISM`
- Publish a runnable CLI container image to GitHub Container Registry
- Add the GitHub Pages documentation site

### Fixed
- Update CI and release validation to invoke the renamed Python CLI

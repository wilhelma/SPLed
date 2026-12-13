# Brief: What would real variant management cost in Teamscale?

## Problem

C/C++ product lines build many variants from one code base. A variant selects components (CMake,
e.g. SPLed's `variants/<V>/parts.cmake`) and features (KConfig → `autoconf.h` with `CONFIG_*`
macros, used in `#ifdef`). Tests, coverage and requirements differ per variant.

Teamscale analyzes a project as **one** configuration. In SPLed (5 variants, project `spled` on the
perf VM) that gives wrong answers:

- **One preprocessor configuration.** The analysis profile defines the union of all `CONFIG_*` macros.
  Code in an `#else` branch disappears: the test `TS_BC-001` in
  `components/brightness_controller/test/test_brightness_controller.cc` sits in the `#else` of
  `CONFIG_BRIGHTNESS_ADJUSTMENT_AUTOMATIC`, so `SWDD_BC-101/201` show as untested, although the
  variants IDEA/Sloemada and Sleep run that test (log: `SpecItemEntityExtractor: Could neither find
  shallow entity in line 100`).
- **References and the verification matrix ignore variants.** Sphinx-Needs data per variant shows that
  `SWDD_LC-200…202` are tested only in Spa and `SWDD_LC-102` not in Spa; Teamscale cannot show this.
  The spec item field `Variants` (TS-49211) is only an attribute.
- **TGA and coverage mix variants.** Partitions `Unit Tests <Variant>` / `SIL Tests <Variant>` exist,
  but a line counts as tested if any variant's test executed it.
- **Findings for all variants at once.** Code that a variant does not build is analyzed anyway; shared
  code is analyzed once with the union macros, and cppcheck/clang-tidy use a merged compile database.

The workaround is one Teamscale project per variant (own profile with that variant's macros, own code
scope, own partitions). It is correct, but has no cross-variant view ("is REQ_43 verified in every
variant that has it?"), duplicates findings in shared code (blacklisting ×N), multiplies PR
votes/check runs, and multiplies analysis effort with the number of variants.

## Task

Estimate what it would cost to support variants **inside one project**, and compare it with the
per-project workaround. Do not implement; read the code and write an estimate.

Look at least at these places, and say for each how deeply "one configuration per project" is built in:

1. **Parsing/preprocessing:** where the analysis profile's *Predefined Preprocessor Macros* reach the
   C/C++ parser; can a file be parsed for several macro sets (per variant) and the results be kept apart?
2. **Findings:** can a finding carry the set of variants it occurs in, and can identical findings in
   shared code be deduplicated across variants (incl. blacklisting, findings tracking, MR deltas)?
3. **Code scope per variant:** file sets per variant (e.g. from a component list) within one project.
4. **Coverage/TGA/TIA:** can partitions be grouped into a variant, so TGA and impacted tests are
   computed per variant and across variants?
5. **Requirements tracing:** code references per variant (from 1), a requirement × variant
   verification matrix, impacted spec items per variant in merge requests (builds on TS-49211:
   `MergeRequestImpactedSpecItemsCalculator`, `Variants` field).
6. **External tools:** cppcheck/clang-tidy with one compile database per variant.
7. **UI/API/MR integration:** where a variant selector or per-variant votes would be needed.

For each option give rough effort (person-weeks), main risks (performance, storage, index
changes, migration), and what could ship first:

- **A. Per-variant projects + cross-project aggregation** (dashboards/portfolio, a requirement ×
  variant view across projects).
- **B. Variants within one project, full:** multi-configuration parsing, variant-tagged findings,
  per-variant TGA/tracing.
- **C. Variants within one project, light:** no multi-configuration parsing; variants only as groups
  of partitions (coverage, tests, spec items) with per-variant TGA, verification matrix and MR impact.

## Material

- SPLed: https://github.com/wilhelma/SPLed (branch `develop`), variants in `variants/`, KConfig
  features in `variants/<V>/config.txt`, SIL tests in `test/sil` (Sleep only).
- Real per-variant Sphinx-Needs output: `.github/teamscale/sphinx-needs-connector/fixtures/<Variant>/needs.json`.
- Per-variant testwise coverage: artifact `teamscale-testwise` of the fork's workflow
  `teamscale-testwise.yml` (`testwise-<Variant>.json`, `testwise-sil-Sleep.json`).

## Result

A short report: per area (1–7) where the single-configuration assumption lives, the estimate per option
(A/B/C), the risks, and a recommendation which option to prototype first.

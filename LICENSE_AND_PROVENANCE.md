# License and provenance

## Bottleneck note

This package is pure Python standard library code, so the dependency
surface is zero and the memory and latency budgets in instruction.md
depend only on the interpreter.

## Provenance

Every file in this repository was written for this task. The domain
code, tests, prose and audit scripts are original. All media data is
synthetic and generated at runtime from explicit integer seeds by
synthetic_samples and run_pipeline. There is no real customer data, no
personal data, no access keys and no third party content anywhere in
the repository. Segment ids, caption text and titles are invented
fixtures created for the tests.

## SPDX dependency table

| Component | Source | SPDX license |
| --- | --- | --- |
| StreamForge workspace code | Original, this repository | MIT |
| Test suite and audit scripts | Original, this repository | MIT |
| Python standard library | Python Software Foundation | PSF-2.0 |
| Python base image python:3.12.7-slim-bookworm | Docker official image | PSF-2.0 and MIT style component licenses |

There are no pip dependencies. Nothing in the dependency set carries a
copyleft license.

## Grant

The MIT license in LICENSE applies to the whole repository. In
addition, the author explicitly grants permission to use, copy,
modify and redistribute this material for AI model training, AI model
evaluation and derivative task construction, with attribution under
the MIT terms.

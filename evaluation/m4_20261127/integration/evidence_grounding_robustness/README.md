# Evidence-grounding robustness package

Start with [the report](REPORT.md), [novelty audit](NOVELTY_AUDIT.md), and [failure analysis](FAILURE_ANALYSIS.md). The frozen case design is in [PROTOCOL.md](PROTOCOL.md) and [PROTOCOL.json](PROTOCOL.json); the machine-readable case list is [MUTATION_MANIFEST.json](MUTATION_MANIFEST.json).

The raw per-case record is [PER_CASE_RESULTS.csv](results/PER_CASE_RESULTS.csv). Family and stage summaries, LaTeX tables, publication figures (PDF/SVG/PNG), manuscript paragraphs, and full checksums are in this directory's `results/`, `MANUSCRIPT_PARAGRAPHS.md`, and `SHA256SUMS.txt`.

Reproduction steps and CPU environment are in [REPRODUCIBILITY.md](REPRODUCIBILITY.md). The runner verifies the genuine Task 8A artifact manifest and cross-binds the original request, accepted argument, generation report, generated graphs, host-validation report and public run metadata before executing any case.

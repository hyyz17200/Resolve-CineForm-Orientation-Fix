# Contributor guidance

Start with [the engineering report](docs/report.md), [maintenance guide](docs/maintenance.md) and [evidence index](evidence/README.md). The tested change addresses source orientation on one Windows Studio build. Keep direct MOV import, native Bayer negotiation, the original signed decoder, pitch and color processing intact.

- Preserve the exact input and output hashes, edit-site verification, backup checks and restoration path. A locator match alone is never sufficient to support a new version. Keep read-only analysis separate from the writer.
- Work on private copies under `local/`. Keep live installation, footage, project library and user sessions untouched without explicit authorization. Never disable trust checks, modify licensing or redistribute vendor files. A request for analysis alone does not authorize deployment.
- Keep raw observations private. Distinguish static findings, measured behavior, inference and unknowns. Preserve historical results, add sanitized records for new runs and update the matrix and its consistency tests. Include original, corrected and rollback cases. A viewer refresh alone cannot establish correct output.
- Review the exact public paths in `.gitignore`. Stage only original source, documentation and reviewed text results. Run `tests\run.cmd` with Resolve closed, `python tests/evidence.py` and `python tests/public_tree.py`. Check the staged diff and commit identity before publication. Do not send material externally without permission.

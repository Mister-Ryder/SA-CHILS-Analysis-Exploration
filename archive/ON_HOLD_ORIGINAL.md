# SA results on hold

These files were moved out of `experiments/` on 2026-10-09 at the user's request. They are retained for later analysis and are excluded from the current 900-second comparison, search curves, and public export. No result in this folder should be treated as an accepted baseline until the SA configuration and resource audit is revisited.

## Preserved material

- `classical_wmis_sa_plain_900s_20261009/`: earlier SA run and audit.
- `classical_wmis_sa_plain_900s_6workers_20261009/`: earlier six-worker run and audit.
- `classical_wmis_sa_plain_900s_6workers_v2_20261009/`: subsequent six-worker raw outputs, traces, and independent audit.
- `sa_c05_fairness_review_20261009/`, `sa_interim_audit_20261009/`, `sa_legacy_resource_audit_20261009/`: SA review evidence.
- `final_collection_20261009/`: formal SA archive and local-ready marker, originally under `experiments/classical_900s_revision_20261009/final_collection_20261009/`.
- `legacy_mixed_20261009/`: SA run outputs and mixed derived reports removed from `experiments/classical_wmis_900s_20261009/`. Original relative paths are preserved below this directory where practical.
- `revision_old_preflight_20261009/`: eight historical preflight coverage files with SA registration, originally under `experiments/classical_900s_revision_20261009/`.
- `resource_snapshot_20261009/`: historical process-resource snapshot containing SA processes.

The cloud copy of the formal SA run remains at `/root/autodl-tmp/cipheur_sa_plain_6workers_v2_900_20261009`, outside the local experiment folder. Paths embedded in preserved JSON files describe their original locations; this relocation did not rewrite evidence.

## Integrity and use

The preserved formal archive is `final_collection_20261009/sa.tar.gz`, SHA-256 `6c7318540aab86022ac16ee5956d8cbcde9eafb10a8a131574c6325118005571`. Its accompanying `sa.local_ready.json` records the source audit and file hashes. The active report and public package omit this archive and all SA scores.

This move is reversible. If SA is revisited, first review its algorithm configuration, initialization, timing scope, and CPU/memory allocation before restoring any result to `experiments/`.

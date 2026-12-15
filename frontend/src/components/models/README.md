# Model presentation components

Reusable artifact pickers and lineage visuals belong here. `LineageGraph` renders the selected model's parent and derived-artifact family from Java's `GET /models/{id}/lineage` response. Each registered artifact is a separate node; a one-parent/many-children relationship means provenance, not shared file ownership. Components display metadata only and never load weights. See [the artifact ERD](../../../../docs/database/erd.md).

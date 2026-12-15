# Model library feature

Lists registered artifacts and links to artifact details/lineage. Model information comes from Java metadata; weights are not fetched into the browser. Derived artifacts should remain distinct from their parents. See [artifact relationships](../../../../docs/database/erd.md) and [model import guide](../../../../docs/user-guide/README.md).

```mermaid
flowchart LR
  user[Local user] --> browse((Browse registered artifacts))
  browse --> details((Inspect metadata and files))
  details --> api[Java model API]
  api --> registry[(Artifact registry)]
  details -. "«extend»" .-> lineage((Trace parent and derived artifacts))
  lineage --> api
  registry --> files[(Local model files remain on disk)]
```

# Project documentation

This documentation set supports four readers: reviewers learning the product, new developers understanding the code, local operators installing/using it, and maintainers verifying acceptance.

## Documentation use case

The documentation reader and maintainer cases are described in [the documentation use case diagram](architecture/use-cases.md#7-documentation-and-testing). Navigation by subject:

| Folder | Read this for |
| --- | --- |
| `architecture/` | Service boundaries, call direction, use cases, job life cycle, adapter/engine separation, capability resolution, security. |
| `api/` | Versioned endpoints, error shape, request conventions, internal AI API. |
| `database/` | Tables, foreign keys, aggregation/composition, cardinality and file-vs-row ownership. |
| `installation/` | Windows prerequisites, install/start/configure. |
| `user-guide/` | User workflows and common recovery steps. |
| `model-formats/` | Format scope, inspection support, and execution limitations. |
| `testing/` | Commands, sample evaluation workflow, acceptance matrix and test evidence. |

Architecture and API documentation describes the implemented system; consult the [acceptance matrix](testing/acceptance-matrix.md) and [release report](release-report.md) for evidence and known gaps. A documented capability is not proof that its live workflow has been accepted.

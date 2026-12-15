# Benchmarking runner

`benchmarking/` runs supported local benchmark measurements and aggregates them with shared statistics helpers. Available metrics depend on the selected backend/tool; latency, TTFT, throughput, resource peaks, and model size must be sourced from actual measurements and clearly distinguish process scope.

Warm-up, repetitions, hardware/runtime metadata, and the sample count affect interpretation. A UI chart is not proof that a benchmark tool ran. See [benchmark acceptance](../../../docs/testing/acceptance-matrix.md), [database run records](../../../docs/database/erd.md), and the [AI use case](../../../docs/architecture/use-cases.md#3-python-ai-execution-service).

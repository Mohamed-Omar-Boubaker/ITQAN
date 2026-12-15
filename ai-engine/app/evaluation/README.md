# Evaluation logic

Implements dataset loading, task-appropriate scoring, generation evaluation, paired comparison, and statistical summaries. Supported metric definitions must match the task: for example, multiple-choice `choice_accuracy`, exact match, token F1, and JSON validity are not interchangeable quality claims.

Generation evaluation uses paired prompts/settings when comparing a baseline and candidate. It records raw samples, configuration, checksums, timing, and confidence summaries. The current real MMLU result is a small single-repetition sample; the interval includes zero. See the [runbook](../../../docs/testing/generation-evaluation.md), [dashboard workflow](../../../docs/user-guide/README.md), and [database limits](../../../docs/database/erd.md).

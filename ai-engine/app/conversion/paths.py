"""A conversion between formats is only offered when an AVAILABLE operation implements it (see capabilities.resolver)."""
from ..capabilities.matrix import CompatibilityMatrix


def valid_targets(matrix: CompatibilityMatrix) -> list[str]:
    return [f.value for f in matrix.reachable_formats]

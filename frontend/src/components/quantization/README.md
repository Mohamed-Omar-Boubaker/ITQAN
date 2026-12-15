# Optimization selection components

Shared engine, operation, and parameter selectors belong here. Options must come from the runtime capability response and use typed allowlisted values. Unavailable engines should show reasons, not selectable fake operations. See [capability resolution](../../../../docs/architecture/capability-resolution.md).

`ProfileManager.tsx` saves, duplicates, loads, deletes, imports, and exports operation-specific configurations. Reset clears the current operation values. Imported JSON is size-limited and structurally checked; profiles contain typed configuration data, not shell commands. Every profile is validated again against the installed engine before execution.

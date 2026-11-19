Refactor the file src/wormhole/cli/cmd_send.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in go.
   - scope: Sender.go
   - line: 96

2. Missing default
   - DPy: Missing default case in _on_status.
   - scope: Sender._on_status
   - line: 120

Only these occurrences are in scope. Edit the files in this repository directly.

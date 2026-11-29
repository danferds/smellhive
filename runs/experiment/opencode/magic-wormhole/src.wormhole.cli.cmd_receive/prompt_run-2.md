Refactor the file src/wormhole/cli/cmd_receive.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 117 chars in go exceeds the maximum length of 100 characters.
   - scope: Receiver.go
   - line: 73

2. Empty catch block
   - DPy: Empty catch block found in go.
   - scope: Receiver.go
   - line: 121

3. Long identifier
   - DPy: Identifier'_start_on_slow_verification_timer' exceeds the maximum length of 30 characters.
   - scope: Receiver._start_on_slow_verification_timer
   - line: 143

4. Missing default
   - DPy: Missing default case in _on_status.
   - scope: Receiver._on_status
   - line: 153

5. Long method
   - DPy: Method '_go' is too long (44 lines).
   - scope: Receiver._go
   - lines: 169-219

Only these occurrences are in scope. Edit the files in this repository directly.

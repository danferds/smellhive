Refactor the file meraki/session/base.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'_network_delete_retry_wait_time' exceeds the maximum length of 30 characters.
   - scope: class SessionBase
   - line: 87

2. Magic number
   - DPy: Magic number 429 used in request.
   - scope: SessionBase.request
   - line: 291

Only these occurrences are in scope. Edit the files in this repository directly.

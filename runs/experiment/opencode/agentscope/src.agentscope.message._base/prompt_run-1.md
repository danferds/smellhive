Refactor the file src/agentscope/message/_base.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in validate_role_content.
   - scope: Msg.validate_role_content
   - line: 121

2. Missing default
   - DPy: Missing default case in append_event.
   - scope: Msg.append_event
   - line: 244

Only these occurrences are in scope. Edit the files in this repository directly.

Refactor the file src/agentscope/app/_service/_chat.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: _report_failure has 6 parameters, exceeding the max of 5.
   - scope: ChatService._report_failure
   - lines: 430-516

Only these occurrences are in scope. Edit the files in this repository directly.

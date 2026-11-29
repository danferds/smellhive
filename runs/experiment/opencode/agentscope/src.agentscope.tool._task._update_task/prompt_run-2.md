Refactor the file src/agentscope/tool/_task/_update_task.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: call has 9 parameters, exceeding the max of 5.
   - scope: TaskUpdate.call
   - lines: 135-269

Only these occurrences are in scope. Edit the files in this repository directly.

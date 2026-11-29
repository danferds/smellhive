Refactor the file meraki/common.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'validate_user_agent' has a cyclomatic complexity of 7, exceeding the max of 6.
   - scope: validate_user_agent
   - lines: 26-51

Only these occurrences are in scope. Edit the files in this repository directly.

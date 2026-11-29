Refactor the file EvoScientist/config/onboard/wizard.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'render_progress' has a cyclomatic complexity of 7, exceeding the max of 6.
   - scope: render_progress
   - lines: 67-106

Only these occurrences are in scope. Edit the files in this repository directly.

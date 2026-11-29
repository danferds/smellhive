Refactor the file health_check/views.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in get.
   - scope: HealthCheckView.get
   - line: 115

2. Magic number
   - DPy: Magic number 200 used in get.
   - scope: HealthCheckView.get
   - line: 121

Only these occurrences are in scope. Edit the files in this repository directly.

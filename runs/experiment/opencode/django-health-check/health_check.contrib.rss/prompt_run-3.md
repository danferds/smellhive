Refactor the file health_check/contrib/rss.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'run' has a cyclomatic complexity of 9, exceeding the max of 6.
   - scope: Feed.run
   - lines: 57-104

2. Long method
   - DPy: Method 'run' is too long (42 lines).
   - scope: Feed.run
   - lines: 57-104

Only these occurrences are in scope. Edit the files in this repository directly.

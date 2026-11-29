Refactor the file panoptic/models.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '__post_init__' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: ScanConfig.__post_init__
   - lines: 67-84

Only these occurrences are in scope. Edit the files in this repository directly.

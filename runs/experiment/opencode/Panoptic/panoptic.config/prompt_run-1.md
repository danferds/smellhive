Refactor the file panoptic/config.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'merge_config' has a cyclomatic complexity of 42, exceeding the max of 6.
   - scope: merge_config
   - lines: 110-224

Only these occurrences are in scope. Edit the files in this repository directly.

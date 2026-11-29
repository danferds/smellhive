Refactor the file bot/exts/info/information.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'create_user_embed' has a cyclomatic complexity of 15, exceeding the max of 6.
   - scope: Information.create_user_embed
   - lines: 265-343

Only these occurrences are in scope. Edit the files in this repository directly.

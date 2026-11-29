Refactor the file bot/utils/message_cache.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in __getitem__ has 3 conditions, more than the recommended 2 conditions.
   - scope: MessageCache.__getitem__
   - line: 151

2. Complex conditional
   - DPy: A conditional in __getitem__ has 3 conditions, more than the recommended 2 conditions.
   - scope: MessageCache.__getitem__
   - line: 173

Only these occurrences are in scope. Edit the files in this repository directly.

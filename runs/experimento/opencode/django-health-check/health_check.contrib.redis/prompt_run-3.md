Refactor the file health_check/contrib/redis.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in _connection_kwargs.
   - scope: Redis._connection_kwargs
   - line: 69

2. Long statement
   - DPy: A line with 164 chars in __post_init__ exceeds the maximum length of 100 characters.
   - scope: Redis.__post_init__
   - line: 105

Only these occurrences are in scope. Edit the files in this repository directly.

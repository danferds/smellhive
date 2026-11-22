Refactor the file ytmusicapi/continuations.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: get_continuations has 7 parameters, exceeding the max of 5.
   - scope: get_continuations
   - lines: 77-113

2. Long identifier
   - DPy: Identifier'get_reloadable_continuation_params' exceeds the maximum length of 30 characters.
   - scope: get_reloadable_continuation_params
   - line: 154

Only these occurrences are in scope. Edit the files in this repository directly.

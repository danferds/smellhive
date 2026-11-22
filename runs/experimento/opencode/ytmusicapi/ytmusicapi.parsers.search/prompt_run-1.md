Refactor the file ytmusicapi/parsers/search.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 2 used in parse_search_result.
   - scope: parse_search_result
   - line: 131

2. Long statement
   - DPy: A line with 103 chars in parse_search_result exceeds the maximum length of 100 characters.
   - scope: parse_search_result
   - line: 188

Only these occurrences are in scope. Edit the files in this repository directly.

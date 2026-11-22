Refactor the file ytmusicapi/parsers/artists.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 101 chars in parse_artists_runs exceeds the maximum length of 100 characters.
   - scope: parse_artists_runs
   - line: 9

Only these occurrences are in scope. Edit the files in this repository directly.

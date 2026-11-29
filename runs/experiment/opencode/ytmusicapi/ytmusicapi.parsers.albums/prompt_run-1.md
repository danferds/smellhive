Refactor the file ytmusicapi/parsers/albums.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 2 used in parse_album_header_2024.
   - scope: parse_album_header_2024
   - line: 64

Only these occurrences are in scope. Edit the files in this repository directly.

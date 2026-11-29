Refactor the file ytmusicapi/parsers/playlists.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'parse_playlist_item' has a cyclomatic complexity of 35, exceeding the max of 6.
   - scope: parse_playlist_item
   - lines: 147-308

2. Long method
   - DPy: Method 'parse_playlist_item' is too long (128 lines).
   - scope: parse_playlist_item
   - lines: 147-308

Only these occurrences are in scope. Edit the files in this repository directly.

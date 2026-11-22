Refactor the file ytmusicapi/parsers/songs.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in parse_song_runs.
   - scope: parse_song_runs
   - line: 66

2. Long method
   - DPy: Method 'parse_song_menu_data' is too long (52 lines).
   - scope: parse_song_menu_data
   - lines: 115-185

3. Missing default
   - DPy: Missing default case in parse_song_menu_data.
   - scope: parse_song_menu_data
   - line: 115

Only these occurrences are in scope. Edit the files in this repository directly.

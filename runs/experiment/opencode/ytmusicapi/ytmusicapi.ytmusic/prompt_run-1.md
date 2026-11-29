Refactor the file ytmusicapi/ytmusic.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '__init__' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: YTMusicBase.__init__
   - lines: 53-163

2. Long parameter list
   - DPy: __init__ has 7 parameters, exceeding the max of 5.
   - scope: YTMusicBase.__init__
   - lines: 53-163

Only these occurrences are in scope. Edit the files in this repository directly.

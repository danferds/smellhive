Refactor the file health_check/contrib/atlassian.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long method
   - DPy: Method '_fetch_incidents' is too long (51 lines).
   - scope: AtlassianStatusPage._fetch_incidents
   - lines: 55-107

2. Long statement
   - DPy: A line with 136 chars in _fetch_incidents exceeds the maximum length of 100 characters.
   - scope: AtlassianStatusPage._fetch_incidents
   - line: 95

Only these occurrences are in scope. Edit the files in this repository directly.

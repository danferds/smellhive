Refactor the file meraki/session/sync.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in _resolve_org_for_limiter.
   - scope: RestSession._resolve_org_for_limiter
   - line: 119

2. Long parameter list
   - DPy: get_pages has 6 parameters, exceeding the max of 5.
   - scope: RestSession.get_pages
   - lines: 218-222

3. Long method
   - DPy: Method '_get_pages_iterator' is too long (73 lines).
   - scope: RestSession._get_pages_iterator
   - lines: 224-307

4. Complex method
   - DPy: Method '_get_pages_legacy' has a cyclomatic complexity of 31, exceeding the max of 6.
   - scope: RestSession._get_pages_legacy
   - lines: 309-408

5. Long parameter list
   - DPy: _get_pages_legacy has 6 parameters, exceeding the max of 5.
   - scope: RestSession._get_pages_legacy
   - lines: 309-408

Only these occurrences are in scope. Edit the files in this repository directly.

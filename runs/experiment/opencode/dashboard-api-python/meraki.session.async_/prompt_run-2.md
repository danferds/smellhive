Refactor the file meraki/session/async_.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Magic number
   - DPy: Magic number 400 used in request.
   - scope: AsyncRestSession.request
   - line: 229

2. Long parameter list
   - DPy: _get_pages_iterator has 6 parameters, exceeding the max of 5.
   - scope: AsyncRestSession._get_pages_iterator
   - lines: 448-552

3. Magic number
   - DPy: Magic number 300 used in _get_pages_iterator.
   - scope: AsyncRestSession._get_pages_iterator
   - line: 493

4. Empty catch block
   - DPy: Empty catch block found in _get_pages_iterator.
   - scope: AsyncRestSession._get_pages_iterator
   - line: 542

5. Long method
   - DPy: Method '_get_pages_legacy' is too long (73 lines).
   - scope: AsyncRestSession._get_pages_legacy
   - lines: 554-642

6. Long parameter list
   - DPy: _get_pages_legacy has 6 parameters, exceeding the max of 5.
   - scope: AsyncRestSession._get_pages_legacy
   - lines: 554-642

Only these occurrences are in scope. Edit the files in this repository directly.

Refactor the file src/testfixtures/replace.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Empty catch block
   - DPy: Empty catch block found in _replace.
   - scope: Replacer._replace
   - line: 39

2. Empty catch block
   - DPy: Empty catch block found in _replace.
   - scope: Replacer._replace
   - line: 44

3. Complex method
   - DPy: Method 'on_class' has a cyclomatic complexity of 8, exceeding the max of 6.
   - scope: Replacer.on_class
   - lines: 179-205

Only these occurrences are in scope. Edit the files in this repository directly.

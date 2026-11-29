Refactor the file custom_components/bambu_lab/pybambu/commands.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A statement with 175 chars in module:commands exceeds the maximum length of 100 characters.
   - scope: module level
   - line: 15

Only these occurrences are in scope. Edit the files in this repository directly.

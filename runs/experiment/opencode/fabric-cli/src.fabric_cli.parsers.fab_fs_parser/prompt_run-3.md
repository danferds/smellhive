Refactor the file src/fabric_cli/parsers/fab_fs_parser.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A statement with 221 chars in register_unassign_parser exceeds the maximum length of 100 characters.
   - scope: register_unassign_parser
   - line: 717

Only these occurrences are in scope. Edit the files in this repository directly.

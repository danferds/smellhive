Refactor the file bot/pagination.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: paginate has 17 parameters, exceeding the max of 5.
   - scope: LinePaginator.paginate
   - lines: 18-60

Only these occurrences are in scope. Edit the files in this repository directly.

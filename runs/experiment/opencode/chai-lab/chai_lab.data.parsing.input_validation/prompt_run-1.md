Refactor the file chai_lab/data/parsing/input_validation.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'constituents_of_modified_fasta' has a cyclomatic complexity of 7, exceeding the max of 6.
   - scope: constituents_of_modified_fasta
   - lines: 15-51

Only these occurrences are in scope. Edit the files in this repository directly.

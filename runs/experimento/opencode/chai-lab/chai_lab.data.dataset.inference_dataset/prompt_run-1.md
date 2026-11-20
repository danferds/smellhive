Refactor the file chai_lab/data/dataset/inference_dataset.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A line with 104 chars in load_chains_from_raw exceeds the maximum length of 100 characters.
   - scope: load_chains_from_raw
   - line: 211

2. Long method
   - DPy: Method 'read_inputs' is too long (57 lines).
   - scope: read_inputs
   - lines: 235-301

Only these occurrences are in scope. Edit the files in this repository directly.

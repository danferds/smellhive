Refactor the file custom_components/bambu_lab/pybambu/bambu_cloud.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method '_test_response' has a cyclomatic complexity of 10, exceeding the max of 6.
   - scope: BambuCloud._test_response
   - lines: 125-147

Only these occurrences are in scope. Edit the files in this repository directly.

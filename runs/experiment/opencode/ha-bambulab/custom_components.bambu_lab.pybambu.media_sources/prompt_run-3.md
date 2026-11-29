Refactor the file custom_components/bambu_lab/pybambu/media_sources.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex conditional
   - DPy: A conditional in _download_request has 4 conditions, more than the recommended 2 conditions.
   - scope: Tcp6000MediaSource._download_request
   - line: 669

Only these occurrences are in scope. Edit the files in this repository directly.

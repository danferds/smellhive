Refactor the file custom_components/bambu_lab/pybambu/mock_mqtt_client.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long statement
   - DPy: A statement with 436 chars in module:mock_mqtt_client exceeds the maximum length of 100 characters.
   - scope: module level
   - line: 1

Only these occurrences are in scope. Edit the files in this repository directly.

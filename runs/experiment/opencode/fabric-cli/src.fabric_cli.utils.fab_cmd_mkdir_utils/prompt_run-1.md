Refactor the file src/fabric_cli/utils/fab_cmd_mkdir_utils.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Complex method
   - DPy: Method 'add_type_specific_payload' has a cyclomatic complexity of 26, exceeding the max of 6.
   - scope: add_type_specific_payload
   - lines: 20-223

2. Missing default
   - DPy: Missing default case in add_type_specific_payload.
   - scope: add_type_specific_payload
   - line: 20

3. Magic number
   - DPy: Magic number 4 used in find_vnet_subnet.
   - scope: find_vnet_subnet
   - line: 779

Only these occurrences are in scope. Edit the files in this repository directly.

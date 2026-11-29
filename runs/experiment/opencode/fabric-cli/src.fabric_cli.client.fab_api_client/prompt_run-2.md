Refactor the file src/fabric_cli/client/fab_api_client.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: do_request has 7 parameters, exceeding the max of 5.
   - scope: do_request
   - lines: 51-269

2. Long identifier
   - DPy: Identifier'_transform_workspace_url_for_private_link_if_needed' exceeds the maximum length of 30 characters.
   - scope: _transform_workspace_url_for_private_link_if_needed
   - line: 529

Only these occurrences are in scope. Edit the files in this repository directly.

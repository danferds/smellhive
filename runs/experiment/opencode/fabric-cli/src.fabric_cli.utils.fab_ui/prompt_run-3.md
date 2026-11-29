Refactor the file src/fabric_cli/utils/fab_ui.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: prompt_select_items
   - line: 51

2. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: _format_key_to_convert_to_title_case
   - line: 646

Only these occurrences are in scope. Edit the files in this repository directly.

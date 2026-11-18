Refactor the file bot/exts/utils/snekbox/_cog.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'build_python_version_switcher_view' exceeds the maximum length of 30 characters.
   - scope: Snekbox.build_python_version_switcher_view
   - line: 168

2. Empty catch block
   - DPy: Empty catch block found in upload_output.
   - scope: Snekbox.upload_output
   - line: 207

3. Complex method
   - DPy: Method 'send_job' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: Snekbox.send_job
   - lines: 374-453

4. Long method
   - DPy: Method 'send_job' is too long (77 lines).
   - scope: Snekbox.send_job
   - lines: 374-453

Only these occurrences are in scope. Edit the files in this repository directly.

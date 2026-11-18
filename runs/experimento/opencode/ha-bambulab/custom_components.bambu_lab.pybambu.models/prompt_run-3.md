Refactor the file custom_components/bambu_lab/pybambu/models.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long message chain
   - DPy: A long chain of attributes has 5 chains, more than the recommended 4 chains.
   - scope: Temperature.print_update
   - line: 560

2. Magic number
   - DPy: Magic number 65535 used in print_update.
   - scope: Temperature.print_update
   - line: 590

3. Long identifier
   - DPy: Identifier'_heatbreak_fan_speed_percentage' exceeds the maximum length of 30 characters.
   - scope: class Fans
   - line: 613

4. Long identifier
   - DPy: Identifier'_secondary_aux_fan_speed_override' exceeds the maximum length of 30 characters.
   - scope: class Fans
   - line: 613

5. Complex method
   - DPy: Method 'print_update' has a cyclomatic complexity of 11, exceeding the max of 6.
   - scope: Fans.print_update
   - lines: 655-693

6. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: Info.print_update
   - line: 2779

7. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: AMSList.active_ams_index
   - line: 3110

8. Long method
   - DPy: Method 'info_update' is too long (45 lines).
   - scope: AMSList.info_update
   - lines: 3135-3206

9. Magic number
   - DPy: Magic number 4 used in info_update.
   - scope: AMSList.info_update
   - line: 3171

10. Long method
   - DPy: Method 'print_update' is too long (42 lines).
   - scope: HMSList.print_update
   - lines: 3731-3791

Only these occurrences are in scope. Edit the files in this repository directly.

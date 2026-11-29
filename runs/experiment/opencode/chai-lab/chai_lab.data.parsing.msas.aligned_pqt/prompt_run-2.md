Refactor the file chai_lab/data/parsing/msas/aligned_pqt.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long identifier
   - DPy: Identifier'parse_aligned_pqt_to_msa_context' exceeds the maximum length of 30 characters.
   - scope: parse_aligned_pqt_to_msa_context
   - line: 63

2. Long Lambda Function
   - DPy: A Lambda with 94 chars in parse_aligned_pqt_to_msa_context exceeds the maximum length of 80 characters.
   - scope: parse_aligned_pqt_to_msa_context
   - line: 104

Only these occurrences are in scope. Edit the files in this repository directly.

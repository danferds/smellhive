Refactor the file chai_lab/data/features/generators/base.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Missing default
   - DPy: Missing default case in cast_feature.
   - scope: cast_feature
   - line: 27

2. Missing default
   - DPy: Missing default case in mask_value.
   - scope: FeatureGenerator.mask_value
   - line: 77

Only these occurrences are in scope. Edit the files in this repository directly.

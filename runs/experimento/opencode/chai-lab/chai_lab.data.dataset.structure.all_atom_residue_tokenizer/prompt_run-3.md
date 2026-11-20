Refactor the file chai_lab/data/dataset/structure/all_atom_residue_tokenizer.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: AllAtomResidueTokenizer._tokenize_per_atom
   - line: 327

2. Missing default
   - DPy: Missing default case in _tokenize_entity.
   - scope: AllAtomResidueTokenizer._tokenize_entity
   - line: 379

3. Magic number
   - DPy: Magic number 32 used in _tokenize_entity.
   - scope: AllAtomResidueTokenizer._tokenize_entity
   - line: 499

Only these occurrences are in scope. Edit the files in this repository directly.

Refactor the file src/agentscope/app/_service/_knowledge_base.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long parameter list
   - DPy: __init__ has 6 parameters, exceeding the max of 5.
   - scope: KnowledgeBaseService.__init__
   - lines: 69-113

2. Magic number
   - DPy: Magic number 20 used in stream_document_content.
   - scope: KnowledgeBaseService.stream_document_content
   - line: 741

Only these occurrences are in scope. Edit the files in this repository directly.

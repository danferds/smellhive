Refactor the file src/agentscope/app/storage/_sql/_storage.py to remove the code smells listed below.
They were reported by DPy, a static analysis tool for Python. The refactoring
must preserve the behavior of the program.

## Code smells

1. Long message chain
   - DPy: A long chain of attributes has 4 chains, more than the recommended 4 chains.
   - scope: AsyncSQLAlchemyStorage._generate_credential_name
   - line: 684

2. Long identifier
   - DPy: Identifier'update_knowledge_document_status' exceeds the maximum length of 30 characters.
   - scope: AsyncSQLAlchemyStorage.update_knowledge_document_status
   - line: 1856

3. Long identifier
   - DPy: Identifier'list_knowledge_documents_with_expired_lease' exceeds the maximum length of 30 characters.
   - scope: AsyncSQLAlchemyStorage.list_knowledge_documents_with_expired_lease
   - line: 1990

Only these occurrences are in scope. Edit the files in this repository directly.

from py_smell_agents.agents.base import AgentResponse
from py_smell_agents.contracts import Edit, Occurrence, RefactoringOutput, TokenUsage

SERVICE = "orders/service.py"


def occurrence(smell_type, function_name, line, details, class_name=""):
    return Occurrence(
        occurrence_id=f"{smell_type}:{function_name}:{line}",
        smell_type=smell_type,
        file=SERVICE,
        module="service",
        class_name=class_name,
        function_name=function_name,
        line_start=line,
        line_end=line,
        details=details,
    )


MAGIC_10 = occurrence(
    "Magic number", "shipping_cost", 32, "Magic number 10 used in shipping_cost."
)
LONG_PARAMS = occurrence(
    "Long parameter list",
    "create_invoice",
    13,
    "create_invoice has 6 parameters, exceeding the max of 5.",
)


def refactoring(*edits, justification="teste"):
    return RefactoringOutput(
        plan="plano",
        edits=[Edit(file=f, old_code=old, new_code=new) for f, old, new in edits],
        justification=justification,
    )


# Edições usadas em vários testes (Magic number 10 em shipping_cost)
MAGIC_FIX = (SERVICE, "weight * 2.5 + 10", "weight * 2.5 + BASE_SHIPPING")
BASE_CONSTANT = (SERVICE, "CENTS = 2\n", "CENTS = 2\nBASE_SHIPPING = 10\n")
RENAME_PARAM = [
    (
        SERVICE,
        "items, discount, tax_rate, currency):",
        "items, discount, tax_rate, currency_code):",
    ),
    (SERVICE, "currency=currency)", "currency=currency_code)"),
]


NO_OUTPUT_ERROR = "No valid RefactoringOutput was returned."


class ScriptedAgent:
    """Agente simulado: devolve uma resposta pré-definida por tentativa (None =
    sem resposta válida) e guarda as requisições recebidas."""

    def __init__(self, *outputs):
        self.outputs = list(outputs)
        self.tokens = TokenUsage(input=100, output=20)
        self.requests = []

    def refactor(self, request):
        self.requests.append(request)
        output = self.outputs[request.attempt - 1]
        return AgentResponse(
            output=output,
            error=None if output else NO_OUTPUT_ERROR,
            tokens=self.tokens,
            tool_calls=["read_function(file='orders/service.py', name='x')"],
        )

from py_smell_agents.contracts import Occurrence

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

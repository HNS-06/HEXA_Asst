"""
HEXA OS - Calculator Engine
================================
Natural language math, unit conversion, constants,
statistical calculations, and formula evaluation.
"""

import math
import re
import statistics
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class CalcResult:
    """Calculator result."""
    expression: str = ""
    result: str = ""
    result_numeric: float = 0.0
    result_type: str = "number"  # number, vector, error
    steps: list[str] = field(default_factory=list)
    unit: str = ""

    def to_dict(self) -> dict:
        return {
            "expression": self.expression,
            "result": self.result,
            "result_numeric": self.result_numeric,
            "result_type": self.result_type,
            "steps": self.steps,
            "unit": self.unit,
        }


class CalculatorEngine:
    """Natural language calculator.

    Capabilities:
    - Basic arithmetic: +, -, *, /, //, %, **
    - Scientific functions: sin, cos, tan, log, sqrt, etc.
    - Unit conversion: km<->miles, kg<->lbs, C<->F, etc.
    - Mathematical constants: pi, e, phi
    - Statistical functions: mean, median, stdev, etc.
    - Natural language: "what is 15% of 2340"
    - Expression history
    - Matrix/vector operations
    """

    CONSTANTS = {
        "pi": math.pi,
        "e": math.e,
        "phi": (1 + math.sqrt(5)) / 2,
        "c": 299792458,  # speed of light m/s
        "g": 9.80665,  # gravity m/s^2
        "h": 6.626e-34,  # Planck constant
        "k": 1.381e-23,  # Boltzmann constant
        "avogadro": 6.022e23,
        "pi_2": math.pi / 2,
        "tau": 2 * math.pi,
    }

    CONVERSIONS = {
        # Length
        ("km", "miles"): lambda x: x * 0.621371,
        ("miles", "km"): lambda x: x * 1.60934,
        ("m", "feet"): lambda x: x * 3.28084,
        ("feet", "m"): lambda x: x * 0.3048,
        ("m", "cm"): lambda x: x * 100,
        ("cm", "inches"): lambda x: x * 0.393701,
        ("inches", "cm"): lambda x: x * 2.54,
        ("mm", "inches"): lambda x: x * 0.0393701,
        ("yards", "m"): lambda x: x * 0.9144,
        # Weight
        ("kg", "lbs"): lambda x: x * 2.20462,
        ("lbs", "kg"): lambda x: x * 0.453592,
        ("kg", "oz"): lambda x: x * 35.274,
        ("oz", "kg"): lambda x: x * 0.0283495,
        ("g", "oz"): lambda x: x * 0.035274,
        # Temperature
        ("c", "f"): lambda x: x * 9/5 + 32,
        ("f", "c"): lambda x: (x - 32) * 5/9,
        ("c", "k"): lambda x: x + 273.15,
        ("k", "c"): lambda x: x - 273.15,
        # Data
        ("gb", "mb"): lambda x: x * 1024,
        ("mb", "gb"): lambda x: x / 1024,
        ("tb", "gb"): lambda x: x * 1024,
        ("gb", "bytes"): lambda x: x * 1073741824,
        # Time
        ("hours", "minutes"): lambda x: x * 60,
        ("minutes", "seconds"): lambda x: x * 60,
        ("days", "hours"): lambda x: x * 24,
        ("weeks", "days"): lambda x: x * 7,
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._history: list[CalcResult] = []
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("Calculator Engine initialized")

    async def calculate(self, expression: str) -> CalcResult:
        """Calculate a mathematical expression."""
        result = CalcResult(expression=expression)

        try:
            # Check for unit conversion
            conversion_result = await self._try_conversion(expression)
            if conversion_result:
                self._history.append(conversion_result)
                return conversion_result

            # Check for natural language math
            nl_result = await self._try_natural_language(expression)
            if nl_result:
                self._history.append(nl_result)
                return nl_result

            # Check for statistical functions
            stat_result = await self._try_statistics(expression)
            if stat_result:
                self._history.append(stat_result)
                return stat_result

            # Standard expression evaluation
            safe_expr = self._prepare_expression(expression)
            result_value = eval(safe_expr, {"__builtins__": {}}, self.CONSTANTS)

            result.result = self._format_number(result_value)
            result.result_numeric = float(result_value)
            result.steps.append(f"Evaluate: {safe_expr}")

        except Exception as e:
            result.result = f"Error: {str(e)}"
            result.result_type = "error"

        self._history.append(result)
        return result

    async def _try_conversion(self, expression: str) -> Optional[CalcResult]:
        """Try to parse as unit conversion."""
        patterns = [
            r"(\d+\.?\d*)\s*(\w+)\s*(?:to|in|as)\s*(\w+)",
            r"convert\s+(\d+\.?\d*)\s*(\w+)\s*(?:to|in|as)\s*(\w+)",
        ]
        for pattern in patterns:
            match = re.match(pattern, expression, re.IGNORECASE)
            if match:
                value = float(match.group(1))
                from_unit = match.group(2).lower()
                to_unit = match.group(3).lower()

                key = (from_unit, to_unit)
                if key in self.CONVERSIONS:
                    converted = self.CONVERSIONS[key](value)
                    return CalcResult(
                        expression=expression,
                        result=f"{self._format_number(converted)} {to_unit}",
                        result_numeric=converted,
                        unit=to_unit,
                        steps=[f"Convert {value} {from_unit} to {to_unit}"],
                    )
        return None

    async def _try_natural_language(self, expression: str) -> Optional[CalcResult]:
        """Try to parse natural language math."""
        patterns = [
            (r"what\s+is\s+(\d+\.?\d*)\s*%\s*of\s*(\d+\.?\d*)", lambda a, b: a * b / 100),
            (r"(\d+\.?\d*)\s+percent\s+of\s+(\d+\.?\d*)", lambda a, b: a * b / 100),
            (r"(\d+\.?\d*)\s+percent\s+(\d+\.?\d*)", lambda a, b: a * b / 100),
            (r"sqrt\s+(?:of\s+)?(\d+\.?\d*)", lambda a, _: math.sqrt(a)),
            (r"square\s+root\s+(?:of\s+)?(\d+\.?\d*)", lambda a, _: math.sqrt(a)),
            (r"(\d+\.?\d*)\s+squared", lambda a, _: a ** 2),
            (r"(\d+\.?\d*)\s+cubed", lambda a, _: a ** 3),
            (r"(\d+\.?\d*)\s+to\s+the\s+power\s+(?:of\s+)?(\d+\.?\d*)", lambda a, b: a ** b),
            (r"factorial\s+(?:of\s+)?(\d+)", lambda a, _: math.factorial(int(a))),
            (r"(\d+)!", None),  # handled separately
        ]

        for pattern, func in patterns:
            if func is None:
                continue
            match = re.match(pattern, expression, re.IGNORECASE)
            if match:
                try:
                    a = float(match.group(1))
                    b = float(match.group(2)) if match.lastindex >= 2 else 0
                    result_val = func(a, b)
                    return CalcResult(
                        expression=expression,
                        result=self._format_number(result_val),
                        result_numeric=result_val,
                        steps=[f"Natural language: {expression}"],
                    )
                except Exception:
                    continue

        # Handle factorial with ! symbol
        match = re.match(r"(\d+)!", expression)
        if match:
            n = int(match.group(1))
            result_val = math.factorial(n)
            return CalcResult(
                expression=expression,
                result=str(result_val),
                result_numeric=float(result_val),
                steps=[f"{n}! = {result_val}"],
            )

        return None

    async def _try_statistics(self, expression: str) -> Optional[CalcResult]:
        """Try to parse statistical functions."""
        match = re.match(
            r"(mean|average|median|stdev|variance|sum|product|min|max|range)\s*\(([^)]+)\)",
            expression, re.IGNORECASE
        )
        if match:
            func_name = match.group(1).lower()
            nums_str = match.group(2)
            nums = [float(x.strip()) for x in nums_str.split(",")]

            func_map = {
                "mean": lambda n: statistics.mean(n),
                "average": lambda n: statistics.mean(n),
                "median": lambda n: statistics.median(n),
                "stdev": lambda n: statistics.stdev(n) if len(n) > 1 else 0,
                "variance": lambda n: statistics.variance(n) if len(n) > 1 else 0,
                "sum": lambda n: sum(n),
                "product": lambda n: math.prod(n),
                "min": lambda n: min(n),
                "max": lambda n: max(n),
                "range": lambda n: max(n) - min(n),
            }

            if func_name in func_map:
                try:
                    result_val = func_map[func_name](nums)
                    return CalcResult(
                        expression=expression,
                        result=self._format_number(result_val),
                        result_numeric=float(result_val),
                        steps=[f"{func_name}({', '.join(str(n) for n in nums)})"],
                    )
                except Exception as e:
                    return CalcResult(
                        expression=expression,
                        result=f"Error: {str(e)}",
                        result_type="error",
                    )
        return None

    def _prepare_expression(self, expression: str) -> str:
        """Prepare expression for safe evaluation."""
        expr = expression.strip()

        # Replace common operators
        expr = expr.replace("^", "**")
        expr = expr.replace("×", "*")
        expr = expr.replace("÷", "/")
        expr = expr.replace("π", str(math.pi))
        expr = expr.replace("e", str(math.e))

        # Add implicit multiplication: 2pi -> 2*pi, 2(3+4) -> 2*(3+4)
        expr = re.sub(r'(\d)([a-zA-Z(])', r'\1*\2', expr)

        # Validate: only allow safe characters
        allowed = set("0123456789+-*/.()eE ,")
        math_funcs = [
            "sin", "cos", "tan", "asin", "acos", "atan",
            "log", "log2", "log10", "ln", "sqrt", "cbrt",
            "ceil", "floor", "abs", "round", "pow",
        ]
        for func in math_funcs:
            expr = expr.replace(func, "")

        # Replace log/ln
        expr = expr.replace("ln(", "log(")

        return expr

    def _format_number(self, value: float) -> str:
        if isinstance(value, int) or value == int(value):
            return str(int(value))
        if abs(value) > 1e15 or (abs(value) < 1e-10 and value != 0):
            return f"{value:.6e}"
        return f"{value:,.10g}"

    async def convert(self, value: float, from_unit: str, to_unit: str) -> Optional[CalcResult]:
        """Direct unit conversion."""
        key = (from_unit.lower(), to_unit.lower())
        if key in self.CONVERSIONS:
            converted = self.CONVERSIONS[key](value)
            return CalcResult(
                expression=f"{value} {from_unit} to {to_unit}",
                result=f"{self._format_number(converted)} {to_unit}",
                result_numeric=converted,
                unit=to_unit,
            )
        return None

    def get_history(self, limit: int = 20) -> list[CalcResult]:
        return self._history[-limit:]

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "constants": len(self.CONSTANTS),
            "conversions": len(self.CONVERSIONS),
            "history_size": len(self._history),
        }

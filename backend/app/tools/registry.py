from dataclasses import dataclass
from typing import Callable

from sqlalchemy.orm import Session

from app.models.entities import User


@dataclass
class ToolResult:
    name: str
    content: str


ToolFn = Callable[[Session, User, str], ToolResult]


TOOLS: dict[str, ToolFn] = {}


def register_tool(name: str):
    def decorator(fn: ToolFn) -> ToolFn:
        TOOLS[name] = fn
        return fn

    return decorator


def execute_tools(db: Session, user: User, message: str, tool_names: list[str]) -> list[ToolResult]:
    results: list[ToolResult] = []
    for name in tool_names:
        tool = TOOLS.get(name)
        if tool:
            results.append(tool(db, user, message))
    return results


def format_tool_results(results: list[ToolResult]) -> str:
    if not results:
        return "未调用工具。"
    return "\n\n".join(f"工具：{result.name}\n{result.content}" for result in results)

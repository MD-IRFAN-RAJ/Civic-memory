from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from app.agents.schemas import AgentInput, AgentOutput

T_in = TypeVar('T_in', bound=AgentInput)
T_out = TypeVar('T_out', bound=AgentOutput)

class BaseAgent(ABC, Generic[T_in, T_out]):
    @abstractmethod
    async def execute(self, payload: T_in) -> T_out:
        """Executes the agent's primary capability."""
        raise NotImplementedError

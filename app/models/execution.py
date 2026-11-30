from pydantic import BaseModel, Field
from typing import Literal


class ExecutionCreate(BaseModel):
    name: str = Field(default="Execução local", min_length=1, max_length=120)
    execution_type: Literal["discovery", "monitoring", "recipe_validation"] = "discovery"
    environment: str = Field(default="QA", min_length=1, max_length=80)
    description: str = Field(default="", max_length=1000)

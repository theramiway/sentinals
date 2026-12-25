from typing import Any, Literal
from pydantic import BaseModel, Field


class HttpProbeArgs(BaseModel):
    """Arguments for executing a single parameterized HTTP test probe."""
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = Field(
        description="HTTP method to execute."
    )
    path: str = Field(
        description="Endpoint path starting with '/', e.g., '/orders'."
    )
    payload: dict[str, Any] | None = Field(
        default=None,
        description="JSON request body for POST/PUT/PATCH requests."
    )
    headers: dict[str, str] | None = Field(
        default=None,
        description="Optional custom headers (e.g., Authorization or role tokens)."
    )
    hypothesis: str = Field(
        description="Specific business rule or edge case this probe is trying to break."
    )


class AuditFinding(BaseModel):
    """A verified business-logic defect or edge-case failure discovered by a probe."""
    rule_id: str = Field(description="ID of the violated rule, e.g., 'RULE-01'.")
    endpoint: str = Field(description="Tested endpoint path.")
    method: str = Field(description="HTTP method used.")
    mutated_payload: dict[str, Any] | None = Field(
        default=None,
        description="The exact payload that triggered the bug."
    )
    expected_behavior: str = Field(description="What the system should have returned.")
    actual_status_code: int = Field(description="Actual HTTP status code observed.")
    actual_response_snippet: str = Field(description="Short excerpt of actual response.")
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class SentinelAuditReport(BaseModel):
    """Final structured audit report generated after all probes complete."""
    target_service: str
    total_probes_executed: int
    passed: bool = Field(description="True only if zero business-logic violations occurred.")
    findings: list[AuditFinding] = Field(default_factory=list)
    summary: str = Field(description="Concise engineering summary of test coverage and results.")
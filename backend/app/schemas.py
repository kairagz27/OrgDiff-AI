"""Validated domain records. Evidence always refers to extracted, immutable blocks."""

from enum import StrEnum
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

EntityId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
EntityLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceBlock(Record):
    id: str
    document_id: str
    document_name: str
    location: str
    text: str
    structured_data: dict[str, Any] | None = None


class SourceReference(Record):
    block_id: str
    document_id: str
    document_name: str
    location: str
    quote: str = Field(min_length=1)


class Department(Record):
    id: EntityId
    name: EntityLabel
    parent_department_id: str | None = None
    description: str = ""
    source_references: list[SourceReference] = Field(default_factory=list)


class Position(Record):
    id: EntityId
    title: EntityLabel
    department_id: str
    reports_to_position_id: str | None = None
    responsibility_ids: list[str] = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list)


class Responsibility(Record):
    id: EntityId
    title: EntityLabel
    description: str = ""
    assigned_position_ids: list[str] = Field(default_factory=list)
    ownership: Literal["unspecified", "shared", "exclusive"] = "unspecified"
    source_references: list[SourceReference] = Field(default_factory=list)


class ReportingRelationship(Record):
    id: EntityId
    from_position_id: str
    to_position_id: str
    source_references: list[SourceReference] = Field(default_factory=list)


class OrganizationSnapshot(Record):
    side: Literal["before", "after"]
    departments: list[Department] = Field(default_factory=list, max_length=500)
    positions: list[Position] = Field(default_factory=list, max_length=2000)
    responsibilities: list[Responsibility] = Field(default_factory=list, max_length=2000)
    reporting_relationships: list[ReportingRelationship] = Field(default_factory=list, max_length=4000)
    coverage: Literal["partial", "complete"] = "partial"
    extraction_method: str = "structured"
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_links(self) -> "OrganizationSnapshot":
        groups = (
            self.departments,
            self.positions,
            self.responsibilities,
            self.reporting_relationships,
        )
        for group in groups:
            ids = [item.id for item in group]
            if len(ids) != len(set(ids)):
                raise ValueError("Entity identifiers must be unique within each type")
        departments = {d.id: d for d in self.departments}
        positions = {p.id: p for p in self.positions}
        responsibilities = {r.id: r for r in self.responsibilities}
        for department in self.departments:
            current = department
            seen = {current.id}
            while current.parent_department_id:
                parent = current.parent_department_id
                if parent not in departments or parent in seen:
                    raise ValueError("Invalid or cyclic department hierarchy")
                seen.add(parent)
                current = departments[parent]
        for position in self.positions:
            if position.department_id not in departments:
                raise ValueError("Position refers to a missing department")
            if set(position.responsibility_ids) - responsibilities.keys():
                raise ValueError("Position refers to a missing responsibility")
            current = position
            seen = {current.id}
            while current.reports_to_position_id:
                manager = current.reports_to_position_id
                if manager not in positions or manager in seen:
                    raise ValueError("Invalid or cyclic position hierarchy")
                seen.add(manager)
                current = positions[manager]
        for responsibility in self.responsibilities:
            if set(responsibility.assigned_position_ids) - positions.keys():
                raise ValueError("Responsibility refers to a missing position")
            for position_id in responsibility.assigned_position_ids:
                if responsibility.id not in positions[position_id].responsibility_ids:
                    raise ValueError("Responsibility assignment must agree in both directions")
        for position in self.positions:
            for responsibility_id in position.responsibility_ids:
                if position.id not in responsibilities[responsibility_id].assigned_position_ids:
                    raise ValueError("Responsibility assignment must agree in both directions")
        reporting_edges: dict[str, set[str]] = {position_id: set() for position_id in positions}
        for position in self.positions:
            if position.reports_to_position_id:
                reporting_edges[position.id].add(position.reports_to_position_id)
        for relation in self.reporting_relationships:
            if (
                relation.from_position_id not in positions
                or relation.to_position_id not in positions
                or relation.from_position_id == relation.to_position_id
            ):
                raise ValueError("Invalid reporting relationship")
            reporting_edges[relation.from_position_id].add(relation.to_position_id)
        # Kahn's algorithm avoids Python recursion limits on a valid deep hierarchy.
        incoming = dict.fromkeys(positions, 0)
        for managers in reporting_edges.values():
            for manager_id in managers:
                incoming[manager_id] += 1
        ready = [key for key, count in incoming.items() if count == 0]
        visited = 0
        while ready:
            position_id = ready.pop()
            visited += 1
            for manager_id in reporting_edges[position_id]:
                incoming[manager_id] -= 1
                if incoming[manager_id] == 0:
                    ready.append(manager_id)
        if visited != len(positions):
            raise ValueError("Cyclic reporting relationships")
        return self


class FindingCategory(StrEnum):
    REMOVED_FUNCTION = "REMOVED_FUNCTION"
    DUPLICATED_FUNCTION = "DUPLICATED_FUNCTION"
    TRANSFERRED_FUNCTION = "TRANSFERRED_FUNCTION"
    ADDED_FUNCTION = "ADDED_FUNCTION"
    RENAMED_ROLE = "RENAMED_ROLE"
    STRUCTURAL_CHANGE = "STRUCTURAL_CHANGE"
    POTENTIAL_CONFLICT = "POTENTIAL_CONFLICT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class Finding(Record):
    id: str = Field(default_factory=lambda: str(uuid4()))
    category: FindingCategory
    title: str
    department: str = ""
    before: str = ""
    after: str = ""
    explanation: str
    evidence: list[SourceReference] = Field(default_factory=list)
    confidence: Literal["supported", "tentative", "insufficient"] = "tentative"
    risk: Literal["low", "medium", "high"] = "medium"
    next_step: str = "Проверьте вывод и подтвердите распределение ответственности."
    review_status: Literal["pending", "confirmed", "rejected", "needs_review"] = "pending"
    before_responsibility_ids: list[str] = Field(default_factory=list)
    after_responsibility_ids: list[str] = Field(default_factory=list)
    matching_method: str = "tfidf"
    similarity: float | None = Field(default=None, ge=0, le=1)


class CandidateMatch(Record):
    before_id: str
    after_id: str | None
    score: float = Field(ge=0, le=1)
    method: str
    conflict: bool = False
    explanation: str = ""
    needs_review: bool = False

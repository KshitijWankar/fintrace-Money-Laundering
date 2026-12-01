"""Validated request contracts for the demo workspace."""
from typing import Literal
from pydantic import BaseModel, Field


class Login(BaseModel):
    role: Literal["analyst", "reviewer"] = "analyst"
    password: str = Field(default="", max_length=1024)


class CaseUpdate(BaseModel):
    action: Literal["assign", "start", "escalate", "dismiss", "note", "request-edd", "hold"]
    reason: str = Field(default="", max_length=2000)


class ReportDraft(BaseModel):
    narrative: str = Field(max_length=30000)
    version: int = Field(ge=0)


class ReportAction(BaseModel):
    action: Literal["validate", "review", "simulate-submit"]
    version: int = Field(ge=1)


class WhatIf(BaseModel):
    amount: float = Field(ge=0, le=10000000, allow_inf_nan=False)
    velocity: int = Field(ge=0, le=1000)
    counterparties: int = Field(ge=0, le=1000)
    dormancy_days: int = Field(ge=0, le=3650)


class Simulation(BaseModel):
    typology: Literal["structuring", "mule", "circular"]

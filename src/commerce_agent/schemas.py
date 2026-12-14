from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Metric(StrEnum):
    GMV = "gmv"
    ORDERS = "orders"
    AOV = "aov"
    LATE_RATE = "late_rate"
    UNITS = "units"
    SKU_COUNT = "sku_count"
    UNIT_PRICE = "unit_price"
    UNITS_PER_ORDER = "units_per_order"
    MAX_PRICE = "max_price"
    MIN_PRICE = "min_price"
    LATE_ORDERS = "late_orders"
    ELIGIBLE_ORDERS = "eligible_orders"


class Cohort(StrictModel):
    field: Literal["items", "skus", "amount"]
    minimum: int = Field(ge=1, le=10000000, strict=True)


class Period(StrictModel):
    label: str = Field(min_length=1, max_length=40)
    start: date
    end: date  # exclusive

    @model_validator(mode="after")
    def valid_range(self):
        if self.end <= self.start:
            raise ValueError("end 必须晚于 start，结束日期不包含在区间中")
        return self


class QuerySpec(StrictModel):
    periods: list[Period] = Field(min_length=1, max_length=2)
    metrics: list[Metric] = Field(default_factory=lambda: [Metric.GMV, Metric.ORDERS, Metric.AOV, Metric.LATE_RATE], min_length=1)
    dimension: Literal["total", "month", "state", "category"] = "total"
    states: list[str] = Field(default_factory=list, max_length=27)
    cohort: Cohort | None = None
    categories: list[str] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def unique(self):
        if len({p.label for p in self.periods}) != len(self.periods):
            raise ValueError("period label 必须唯一")
        if len(set(self.metrics)) != len(self.metrics):
            raise ValueError("metrics 不得重复")
        return self


class AnalysisPlan(StrictModel):
    action: Literal["analyze", "clarify", "unsupported"]
    message: str = Field(max_length=800)
    spec: QuerySpec | None = None
    dimensions: list[Literal["total", "month", "state", "category"]] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_spec(self):
        if self.action == "analyze" and self.spec is None:
            raise ValueError("analyze 需要 spec")
        if self.action != "analyze" and not self.message.strip():
            raise ValueError("澄清或不支持时需要说明")
        return self


class QueryRequest(StrictModel):
    sql: str = Field(min_length=1, max_length=20000)
    spec: QuerySpec


class Finding(StrictModel):
    query_id: str
    period: str
    group_key: str
    metric: Metric
    observation: str = Field(max_length=240)


class ReportDraft(StrictModel):
    summary: str = Field(max_length=1200)
    findings: list[Finding] = Field(default_factory=list, max_length=12)
    limitations: list[str] = Field(default_factory=list, max_length=8)


class CreateAnalysis(StrictModel):
    question: str = Field(min_length=1, max_length=4000)
    variant: Literal["verified", "baseline", "compiled", "v2"] = "verified"


class ResumeAnalysis(StrictModel):
    answer: str = Field(min_length=1, max_length=2000)

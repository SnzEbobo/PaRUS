from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

SchemaEra = Literal["legacy_partial", "full_computed"]
ComputedColsSource = Literal["none_legacy_null", "model_estimated"]
VenueType = Literal["inland_lake", "reservoir", "coastal_tidal"]
DrillSourceType = Literal["measured", "data_quality", "model_estimated"]
LossMetricKey = Literal["vmg_vs_median_m", "tack_vs_median_m", "start_penalty_m", "penalty_loss_m"]
DqFlag = Literal["vmg_gt_sog", "gps_gap", "rudder_stuck", "heel_spike", "track_len_mismatch"]


class DebriefCounts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int = Field(ge=0)
    full_computed: int = Field(ge=0)
    legacy_partial: int = Field(ge=0)
    cohort_eligible: int = Field(ge=0)

    @model_validator(mode="after")
    def check_era_sum(self) -> "DebriefCounts":
        if self.full_computed + self.legacy_partial != self.total:
            raise ValueError("full_computed + legacy_partial должно быть равно total")
        if self.cohort_eligible > self.total:
            raise ValueError("cohort_eligible не может превышать total")
        return self


class DebriefMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_era: SchemaEra
    computed_cols_source: ComputedColsSource
    physics_model_version: Optional[str] = Field(default=None, examples=["v5.2_hiking_arms"])
    spec_hash: Optional[str] = Field(default=None, min_length=12, max_length=12, examples=["7c4e91b2a03d"])
    skill_state_hash: Optional[str] = Field(default=None, min_length=12, max_length=12)
    class_key: str = Field(examples=["optimist"])
    venue_type: VenueType = "inland_lake"
    season_bucket: Optional[str] = Field(default=None, examples=["winter_or_offseason"])
    dq_score: float = Field(ge=0.0, le=1.0)
    dq_flags: list[DqFlag] = Field(default_factory=list)
    eligible_for_cohort: bool

    @model_validator(mode="after")
    def check_consistency(self) -> "DebriefMeta":
        if self.schema_era == "legacy_partial":
            if self.computed_cols_source != "none_legacy_null":
                raise ValueError("Для legacy_partial допустим только none_legacy_null")
            if self.physics_model_version is not None or self.skill_state_hash is not None:
                raise ValueError("Для legacy_partial версии модели и навыков должны быть null")
        if self.eligible_for_cohort != (self.dq_score >= 0.80):
            raise ValueError("eligible_for_cohort должно совпадать с условием dq_score >= 0.80")
        return self


class CohortInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    venue_type: VenueType
    race_num: Optional[int] = None
    water_state: str = Field(default="unknown", examples=["smooth", "normal", "wavy", "unknown"])
    cohort_n: int = Field(ge=0)


class FleetPercentiles(BaseModel):
    model_config = ConfigDict(extra="forbid")

    avg_vmg_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    tack_clean_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class DistanceImpact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vmg_vs_median_m: Optional[float] = None
    tack_vs_median_m: Optional[float] = None
    tack_loss_source: Literal["row_tacks_count", "fleet_median_tacks"]
    start_penalty_m: Optional[float] = None
    penalty_loss_m: Optional[float] = None


class FindingItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    evidence: str


class DiagnosisBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cohort: CohortInfo
    fleet_percentiles: FleetPercentiles
    distance_impact_m: DistanceImpact
    findings: list[FindingItem] = Field(default_factory=list)


class DrillItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    evidence: str
    estimated_loss_m: Optional[float] = Field(default=None, ge=0.0)
    source_type: DrillSourceType
    priority: int = Field(ge=0, le=4)
    loss_metric: Optional[LossMetricKey] = None
    conditions: str
    drill: str
    duration_min: int = Field(ge=1, le=60)
    coach_focus: str
    pass_criteria: str


class DebriefRowItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    race_num: Optional[int] = None
    sail_number: Optional[str] = None
    coach_id: Optional[str] = None
    athlete_name: Optional[str] = None
    ts: Optional[str] = None
    meta: DebriefMeta
    diagnosis: DiagnosisBlock
    drills: list[DrillItem] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def block_model_drills_on_legacy(self) -> "DebriefRowItem":
        if self.meta.schema_era == "legacy_partial":
            for d in self.drills:
                if d.source_type == "model_estimated":
                    raise ValueError(f"Правило {d.code} (model_estimated) запрещено для legacy_partial")
        return self


class EngineeringDebriefResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: Literal["/api/v5/trener_docs/engineering_debrief_from_db"] = (
        "/api/v5/trener_docs/engineering_debrief_from_db"
    )
    contract_version: Literal["debrief_v5.2"] = "debrief_v5.2"
    counts: DebriefCounts
    items: list[DebriefRowItem] = Field(default_factory=list)

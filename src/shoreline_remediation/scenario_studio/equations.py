"""Scenario Studio endpoint and equation contracts (workspace schema shoreline-scenario-workspace/1).

A contract names the parameters a scenario must supply for one endpoint, their units, roles and mathematical domains, the
intervention dates it uses, any endpoint metadata it requires, and the formula the runner evaluates. Planned endpoints are
listed so that a well-formed request for them is reported as "not implemented yet" rather than as invalid input.

Implemented (calculated by scenario_studio.retreat.run, which dispatches by equation):
- retreat_piecewise_rate/1 (Stage S2), endpoint cumulative_shoreline_retreat;
- cover_temporary_change/1 (Stage S5), endpoint total_vegetation_cover;
- concentration_first_order/1 (Stage S5), endpoint soil_contaminant_concentration.

Every equation is arithmetic on explicit user assumptions. None is an ecological recovery forecast, a chemical fate model or a
demonstrated treatment effect. Endpoints are independent: no equation reads another endpoint's values.

Endpoint identifiers for retreat and vegetation cover are shared with the research projections catalogue. The generic soil
endpoint is new: the catalogue's 'soil_tpah' is the Bay Jimmy 0-10 cm tPAH quantity, so it stays planned here rather than being
widened to any analyte.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from src.shoreline_remediation.projections import catalogue as PC

RETREAT_ENDPOINT = "cumulative_shoreline_retreat"
RETREAT_EQUATION = "retreat_piecewise_rate/1"
COVER_ENDPOINT = "total_vegetation_cover"
COVER_EQUATION = "cover_temporary_change/1"
CONC_ENDPOINT = "soil_contaminant_concentration"
CONC_EQUATION = "concentration_first_order/1"
CADENCES = PC.CADENCES                  # same sampling vocabulary as the projections runner (monthly / quarterly / annual)
ROLES = ("initial", "reference", "intervention")
CONC_UNIT = "{concentration_unit}"      # resolved from the scenario's endpoint_metadata.concentration_unit
CONCENTRATION_UNITS = ("mg/kg", "µg/kg")
DEPTH_UNITS = ("cm", "m")
MASS_BASES = ("dry", "wet")
DECAY_OPTIONS = {"none": "no decay: the reference holds the initial concentration",
                 "first_order_half_life": "first-order approach to background with a stated half-life"}


@dataclass(frozen=True)
class Parameter:
    name: str
    unit: str
    role: str                           # initial | reference | intervention
    meaning: str
    lo: float | None = None             # mathematical domain of the parameter (None = unbounded)
    hi: float | None = None
    lo_open: bool = False               # True: the value must be strictly greater than lo
    when: tuple | None = None           # (metadata field, value): the parameter exists only under that metadata choice


@dataclass(frozen=True)
class MetaField:
    name: str
    kind: str                           # text | number | choice
    meaning: str
    choices: tuple = ()


@dataclass(frozen=True)
class EquationContract:
    equation_id: str
    endpoint: str
    unit: str
    parameters: tuple
    formula: str
    sign_convention: str
    time_convention: str
    implemented_by: str
    intervention_dates: tuple = ("start_date", "end_date")
    metadata: tuple = ()
    runner_version: str = ""

    def params(self, role: str, metadata: dict | None = None) -> dict:
        """The parameters of one role under this scenario's metadata, with units resolved (for example the concentration
        unit). Parameters gated by a metadata choice appear only under that choice."""
        md = metadata or {}
        out = {}
        for p in self.parameters:
            if p.role != role or (p.when is not None and md.get(p.when[0]) != p.when[1]):
                continue
            out[p.name] = replace(p, unit=md.get("concentration_unit", "")) if p.unit == CONC_UNIT else p
        return out

    def output_unit(self, metadata: dict | None = None) -> str:
        return (metadata or {}).get("concentration_unit", "") if self.unit == CONC_UNIT else self.unit


RETREAT_PIECEWISE_RATE = EquationContract(
    equation_id=RETREAT_EQUATION,
    endpoint=RETREAT_ENDPOINT,
    unit="m",
    parameters=(
        Parameter("initial_cumulative_retreat", "m", "initial",
                  "cumulative landward retreat of the point's own reference line at the scenario start date (often 0)"),
        Parameter("retreat_rate", "m/yr", "reference", "constant retreat rate of the user-defined no-intervention reference"),
        Parameter("rate_change", "m/yr", "intervention",
                  "assumed signed change to the reference rate while the intervention is in effect"),
    ),
    formula=("reference(t) = R0 + r * (t - t0); intervention(t) = reference(t) + d * max(0, min(t, e) - max(s, t0)), with "
             "R0 initial_cumulative_retreat, r retreat_rate, d rate_change, t0 scenario start, s/e intervention start/end"),
    sign_convention=("positive = landward retreat (land lost); a negative rate or treated rate means an assumed seaward "
                     "advance. A negative rate_change means slower retreat."),
    time_convention=("calendar decimal years from actual dates (recovery_trajectories.decimal_year), so the output cadence "
                     "cannot change any value; after the effect end the reference rate resumes and the gained or lost "
                     "distance is kept; rate_change 0 reproduces the reference exactly"),
    implemented_by="scenario_studio.retreat (Stage S2), reusing projections.projection kernels",
    runner_version="scenario-studio-retreat-runner/1",
)

COVER_TEMPORARY_CHANGE = EquationContract(
    equation_id=COVER_EQUATION,
    endpoint=COVER_ENDPOINT,
    unit="%",
    parameters=(
        Parameter("initial_cover", "%", "initial", "total vegetation cover at the scenario start date, percent of ground area",
                  lo=0.0, hi=100.0),
        Parameter("peak_change", "percentage points", "intervention",
                  "assumed signed change in percentage points at the peak date (40% + 10 percentage points = 50%, not 44%)"),
    ),
    formula=("reference(t) = C0 (held constant); intervention(t) = C0 + D(t), where D rises linearly from 0 at the effect "
             "start s to the peak change P at the peak date p, falls linearly back to 0 at the effect end e, and is 0 "
             "before s and after e (projections.cover.difference)"),
    sign_convention="cover in percent (0-100); a negative peak change means less cover than the reference",
    time_convention=("calendar decimal years from actual dates; the effect is temporary and the intervention arm returns to "
                     "the reference after e. Domain: 0 <= cover <= 100 at every date; because the reference is constant "
                     "and D is piecewise linear, the extremes lie at the start, s, p, e or the horizon end, and all are "
                     "checked. A trajectory that leaves 0-100 is rejected, never clipped"),
    implemented_by="scenario_studio.cover (Stage S5), reusing projections.cover.difference",
    intervention_dates=("start_date", "peak_date", "end_date"),
    runner_version="scenario-studio-cover-runner/1",
)

CONCENTRATION_FIRST_ORDER = EquationContract(
    equation_id=CONC_EQUATION,
    endpoint=CONC_ENDPOINT,
    unit=CONC_UNIT,
    parameters=(
        Parameter("initial_concentration", CONC_UNIT, "initial",
                  "concentration of the stated analyte in the stated matrix, depth and mass basis at the scenario start",
                  lo=0.0),
        Parameter("background", CONC_UNIT, "reference",
                  "concentration the reference approaches (0 <= background <= initial concentration)", lo=0.0),
        Parameter("half_life", "yr", "reference", "time for the excess above background to halve under the reference",
                  lo=0.0, lo_open=True, when=("decay", "first_order_half_life")),
        Parameter("reduction_fraction", "fraction", "intervention",
                  "assumed instantaneous fraction of the excess above background removed from the concentration on the "
                  "event date (0 = none, 1 = down to background)", lo=0.0, hi=1.0),
    ),
    formula=("excess E(t) = (C0 - B) * exp(-k (t - t0)) with k = ln 2 / half-life (k = 0 under 'no decay'); "
             "reference(t) = B + E(t); intervention(t) = reference(t) before the event date d and B + (1 - f) * E(t) from d "
             "on, so the same decay law continues after the event"),
    sign_convention="concentration in the stated unit; it declines towards background and never below it",
    time_convention=("calendar decimal years from actual dates. On the event date d two rows are written: "
                     "'intervention_pre' (the value just before the event, equal to the reference) and 'intervention_post' "
                     "(just after it); the jump is drawn as a vertical step, never interpolated. f = 0 reproduces the "
                     "reference exactly; f = 1 gives the background from d on. This models concentration only: it is not "
                     "degradation, destruction, mass removal or recovery"),
    implemented_by="scenario_studio.concentration (Stage S5); projections.pah is not reused because it reduces the total "
                   "concentration with a zero background",
    intervention_dates=("start_date",),
    metadata=(
        MetaField("analyte", "text", "analyte or defined analyte sum, for example 'total PAH (43 compounds)'"),
        MetaField("matrix", "text", "soil or sediment matrix, for example 'marsh soil'"),
        MetaField("depth_top", "number", "top of the depth interval (>= 0)"),
        MetaField("depth_bottom", "number", "bottom of the depth interval (> top)"),
        MetaField("depth_unit", "choice", "depth unit", DEPTH_UNITS),
        MetaField("mass_basis", "choice", "dry or wet mass basis (no conversion is done)", MASS_BASES),
        MetaField("concentration_unit", "choice", "concentration unit (no conversion is done)", CONCENTRATION_UNITS),
        MetaField("decay", "choice", "reference decay assumption", tuple(DECAY_OPTIONS)),
    ),
    runner_version="scenario-studio-concentration-runner/1",
)

# S8.2 (28 Nov 2026): recovery-shaped equations. They are added as second versions of their endpoints, so every existing
# workspace, default and identity is unchanged (editor and the endpoint chooser still start from the first version). Both are
# assumed curve shapes on user-stated parameters: neither is fitted to a site, and neither is a validated recovery model.
RETREAT_DECAY_EQUATION = "retreat_decaying_excess/1"
COVER_LOGISTIC_EQUATION = "cover_logistic_recovery/1"

RETREAT_DECAYING_EXCESS = EquationContract(
    equation_id=RETREAT_DECAY_EQUATION,
    endpoint=RETREAT_ENDPOINT,
    unit="m",
    parameters=(
        Parameter("initial_cumulative_retreat", "m", "initial",
                  "cumulative landward retreat of the point's own reference line at the scenario start date (often 0)"),
        Parameter("background_rate", "m/yr", "reference",
                  "long-run retreat rate that the reference approaches (positive = landward)"),
        Parameter("excess_rate", "m/yr", "reference",
                  "additional retreat rate at the scenario start that decays away (for example faster erosion just after "
                  "oiling); 0 reproduces a constant rate"),
        Parameter("excess_half_life", "yr", "reference", "time for the excess rate to halve", lo=0.0, lo_open=True),
        Parameter("rate_change", "m/yr", "intervention",
                  "assumed signed change to the retreat rate while the intervention is in effect"),
    ),
    formula=("rate(t) = b + E * exp(-k (t - t0)), k = ln 2 / half-life; reference(t) = R0 + b (t - t0) + (E / k) (1 - "
             "exp(-k (t - t0))); intervention(t) = reference(t) + d * max(0, min(t, e) - max(s, t0)), with b background_rate, "
             "E excess_rate, R0 initial_cumulative_retreat, d rate_change and s/e the intervention start/end"),
    sign_convention="positive = landward retreat; a negative rate means an assumed seaward advance; negative d = slower retreat",
    time_convention=("calendar decimal years from actual dates; the gained or lost distance is kept after the effect end; "
                     "rate_change 0 reproduces the reference; excess_rate 0 reproduces retreat_piecewise_rate/1"),
    implemented_by="scenario_studio.recovery (Stage S8.2)",
    runner_version="scenario-studio-recovery-runner/1",
)

COVER_LOGISTIC_RECOVERY = EquationContract(
    equation_id=COVER_LOGISTIC_EQUATION,
    endpoint=COVER_ENDPOINT,
    unit="%",
    parameters=(
        Parameter("initial_cover", "%", "initial", "total vegetation cover at the scenario start date (above 0 and below the "
                  "target)", lo=0.0, hi=100.0, lo_open=True),
        Parameter("target_cover", "%", "reference", "cover that the reference recovers towards (above the initial cover)",
                  lo=0.0, hi=100.0, lo_open=True),
        Parameter("recovery_rate", "1/yr", "reference", "logistic recovery rate of the reference (0 = no recovery)", lo=0.0),
        Parameter("recovery_rate_change", "1/yr", "intervention",
                  "assumed signed change to the recovery rate while the intervention is in effect"),
    ),
    formula=("u(t) = ln(C0 / (K - C0)) + r (t - t0) + d * max(0, min(t, e) - max(s, t0)); cover(t) = K / (1 + exp(-u(t))); "
             "reference has d = 0. C0 initial_cover, K target_cover, r recovery_rate, d recovery_rate_change"),
    sign_convention="cover in percent (0-100); a positive rate change means faster recovery, a negative one slower recovery",
    time_convention=("calendar decimal years from actual dates; the logistic is solved exactly in its log-odds form, so a "
                     "piecewise rate needs no time stepping. Cover stays strictly between 0 and the target; the initial "
                     "cover must be below the target. After the effect end the reference rate resumes and the gained or "
                     "lost progress is kept; recovery_rate_change 0 reproduces the reference"),
    implemented_by="scenario_studio.recovery (Stage S8.2)",
    runner_version="scenario-studio-recovery-runner/1",
)

CONTRACTS = {c.equation_id: c for c in (RETREAT_PIECEWISE_RATE, COVER_TEMPORARY_CHANGE, CONCENTRATION_FIRST_ORDER,
                                        RETREAT_DECAYING_EXCESS, COVER_LOGISTIC_RECOVERY)}
ENDPOINT_EQUATIONS = {RETREAT_ENDPOINT: (RETREAT_EQUATION, RETREAT_DECAY_EQUATION),
                      COVER_ENDPOINT: (COVER_EQUATION, COVER_LOGISTIC_EQUATION),
                      CONC_ENDPOINT: (CONC_EQUATION,)}
EQUATION_LABELS = {RETREAT_EQUATION: "Constant rate", RETREAT_DECAY_EQUATION: "Fast at first, then slowing (decaying excess)",
                   COVER_EQUATION: "Constant reference with a temporary change",
                   COVER_LOGISTIC_EQUATION: "Recovery towards a target (logistic)",
                   CONC_EQUATION: "First-order decline to background"}
ENDPOINT_LABELS = {RETREAT_ENDPOINT: "Cumulative shoreline retreat", COVER_ENDPOINT: "Total vegetation cover",
                   CONC_ENDPOINT: "Soil contaminant concentration"}

# Well-formed endpoint names whose Scenario Studio contract is not defined (reported as "not implemented", not as invalid).
PLANNED_ENDPOINTS = {
    "soil_tpah": ("The Bay Jimmy soil tPAH endpoint (0-10 cm, Zengel et al. S1 Table semantics) has no Scenario Studio "
                  "contract. For a hypothetical soil scenario use 'soil_contaminant_concentration' with an explicit analyte, "
                  "matrix, depth and mass basis."),
}

from __future__ import annotations

from enum import Enum
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="Cobot Collaboration Demo API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SafetyMode(str, Enum):
    NORMAL = "normal"
    REDUCED = "reduced"
    STOPPED = "stopped"


class HumanZone(str, Enum):
    CLEAR = "clear"
    OCCUPIED = "occupied"


class TaskStep(str, Enum):
    IDLE = "idle"
    INSPECT_FIXTURE = "inspect_fixture"
    PICKUP_HOUSING = "pickup_housing"
    MOVE_TO_STATION_2 = "move_to_station_2"
    HOLD_SAFE_WAYPOINT = "hold_safe_waypoint"
    ASSEMBLE = "assemble"
    WAIT_CONFIRMATION = "wait_confirmation"
    WAIT_LOADED_FIXTURE = "wait_loaded_fixture"
    ERROR_TOOL_MISSING = "error_tool_missing"


class WorkcellState(BaseModel):
    robot_name: str = "Cobot-1"
    current_task: str = "Load housing to station 2"
    task_step: TaskStep = TaskStep.PICKUP_HOUSING
    next_waypoint: str = "safe_transfer_pose"
    safety_mode: SafetyMode = SafetyMode.REDUCED
    human_zone: HumanZone = HumanZone.CLEAR
    part_present: bool = True
    fixture_loaded: bool = True
    tool_present: bool = True
    cycle_confidence: float = Field(default=0.96, ge=0.0, le=1.0)
    waiting_reason: Optional[str] = None


class QuestionRequest(BaseModel):
    question: str
    state: WorkcellState


class QuestionResponse(BaseModel):
    question_type: str
    answer_text: str
    speak_text: str
    confidence: float
    source_state: WorkcellState


class SpeakRequest(BaseModel):
    text: str


class SpeakResponse(BaseModel):
    ok: bool
    engine: str
    text: str


class TranscribeResponse(BaseModel):
    text: str
    note: str


DEFAULT_STATE = WorkcellState()
CURRENT_STATE = WorkcellState()


SCENARIOS: dict[str, WorkcellState] = {
    "normal_cycle": WorkcellState(),
    "operator_enters_zone": WorkcellState(
        task_step=TaskStep.HOLD_SAFE_WAYPOINT,
        human_zone=HumanZone.OCCUPIED,
        next_waypoint="hold_point_1",
        waiting_reason="the shared zone is occupied",
    ),
    "fixture_empty": WorkcellState(
        task_step=TaskStep.WAIT_LOADED_FIXTURE,
        fixture_loaded=False,
        part_present=False,
        next_waypoint="home_pose",
        waiting_reason="the fixture is empty",
    ),
    "tool_missing": WorkcellState(
        task_step=TaskStep.ERROR_TOOL_MISSING,
        tool_present=False,
        safety_mode=SafetyMode.STOPPED,
        next_waypoint="safe_stop",
        waiting_reason="the required tool is missing",
        cycle_confidence=0.31,
    ),
    "waiting_confirmation": WorkcellState(
        task_step=TaskStep.WAIT_CONFIRMATION,
        waiting_reason="operator confirmation is required",
    ),
}


def classify_question(question: str) -> str:
    q = question.lower().strip()
    if any(token in q for token in ["what will you do next", "what do you do next", "next step", "do next"]):
        return "ask_next_action"
    if any(token in q for token in ["why are you waiting", "why are you stopped", "why are you paused"]):
        return "ask_why_waiting"
    if any(token in q for token in ["pick the part first", "remove the part", "take the part"]):
        return "ask_if_human_picks_part"
    if any(token in q for token in ["enter the zone", "enter the shared area", "step into the zone"]):
        return "ask_if_human_enters_zone"
    if "fixture" in q and ("empty" in q or "not loaded" in q):
        return "ask_if_fixture_empty"
    if "tool" in q and any(token in q for token in ["missing", "gone", "not present"]):
        return "ask_if_tool_missing"
    if any(token in q for token in ["what do you need from me", "need from me now", "what do you need"]):
        return "ask_operator_need"
    return "generic_explanation"


def describe_next_action(state: WorkcellState) -> str:
    if state.safety_mode == SafetyMode.STOPPED:
        return "I am stopped and will not continue until the stop condition is cleared."
    if not state.tool_present:
        return "Next I will remain stopped and request manual intervention because the required tool is missing."
    if not state.fixture_loaded:
        return "Next I will wait for a loaded fixture before starting the cycle."
    if state.human_zone == HumanZone.OCCUPIED:
        return "Next I will hold at the safe waypoint and wait until the shared zone is clear."

    mapping = {
        TaskStep.IDLE: "Next I will wait for the next production cycle to begin.",
        TaskStep.INSPECT_FIXTURE: "Next I will inspect the fixture and verify that the part is present.",
        TaskStep.PICKUP_HOUSING: "Next I will move to tray B, pick the housing, and prepare for transfer.",
        TaskStep.MOVE_TO_STATION_2: "Next I will move to station 2 and align the part for handoff or assembly.",
        TaskStep.HOLD_SAFE_WAYPOINT: "Next I will remain at the safe waypoint until it is safe to continue.",
        TaskStep.ASSEMBLE: "Next I will perform the assembly step and then verify the result.",
        TaskStep.WAIT_CONFIRMATION: "Next I will wait for your confirmation before continuing the transfer.",
        TaskStep.WAIT_LOADED_FIXTURE: "Next I will wait for the fixture to be loaded.",
        TaskStep.ERROR_TOOL_MISSING: "Next I will stay stopped because the tool is missing.",
    }
    return mapping.get(state.task_step, "Next I will continue the programmed collaborative sequence.")


def describe_waiting_reason(state: WorkcellState) -> str:
    if state.safety_mode == SafetyMode.STOPPED:
        return "I am waiting because the system is in a stopped safety state."
    if state.human_zone == HumanZone.OCCUPIED:
        return "I am waiting because a person is inside the shared zone, so I am holding position for safety."
    if not state.fixture_loaded:
        return "I am waiting because the fixture is not loaded."
    if not state.tool_present:
        return "I am waiting because the required tool is missing."
    if state.waiting_reason:
        return f"I am waiting because {state.waiting_reason}."
    if state.task_step == TaskStep.WAIT_CONFIRMATION:
        return "I am waiting for your confirmation before I continue."
    return "I am not currently in a waiting state. I am ready to continue the cycle."


def explain_hypothetical(question_type: str) -> str:
    if question_type == "ask_if_human_picks_part":
        return (
            "If you pick the part first, I will detect that the pickup location is empty, "
            "cancel my pickup motion, and wait for the next valid cycle condition."
        )
    if question_type == "ask_if_human_enters_zone":
        return (
            "If you enter the shared zone, I will slow down or hold at a safe waypoint, "
            "depending on the active safety setting, and I will resume only when the zone is clear."
        )
    if question_type == "ask_if_fixture_empty":
        return (
            "If the fixture is empty, I will not attempt assembly. "
            "I will report the missing part condition and wait for a loaded fixture."
        )
    if question_type == "ask_if_tool_missing":
        return (
            "If the tool is missing, I will stop the affected operation, "
            "report the fault, and request manual intervention."
        )
    return "I will adapt my behavior based on the current task state and safety conditions."


def explain_operator_need(state: WorkcellState) -> str:
    if not state.fixture_loaded:
        return "I need you to load the fixture so I can continue the cycle."
    if not state.tool_present:
        return "I need you to restore or confirm the required tool before I continue."
    if state.task_step == TaskStep.WAIT_CONFIRMATION:
        return "I need your confirmation before I continue."
    if state.human_zone == HumanZone.OCCUPIED:
        return "I need the shared zone to be clear before I continue moving."
    return "Right now I do not need any action from you. I am ready to continue."


def answer_question(question: str, state: WorkcellState) -> QuestionResponse:
    question_type = classify_question(question)
    if question_type == "ask_next_action":
        answer = describe_next_action(state)
        confidence = 0.96
    elif question_type == "ask_why_waiting":
        answer = describe_waiting_reason(state)
        confidence = 0.95
    elif question_type in {
        "ask_if_human_picks_part",
        "ask_if_human_enters_zone",
        "ask_if_fixture_empty",
        "ask_if_tool_missing",
    }:
        answer = explain_hypothetical(question_type)
        confidence = 0.93
    elif question_type == "ask_operator_need":
        answer = explain_operator_need(state)
        confidence = 0.94
    else:
        answer = (
            "Based on the current task state, I will continue the collaborative sequence safely "
            "and explain my next step before moving."
        )
        confidence = 0.72
    return QuestionResponse(
        question_type=question_type,
        answer_text=answer,
        speak_text=answer,
        confidence=confidence,
        source_state=state,
    )


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Cobot Collaboration Demo API is running."}


@app.get("/api/workcell/state", response_model=WorkcellState)
def get_workcell_state() -> WorkcellState:
    return CURRENT_STATE


@app.post("/api/workcell/state", response_model=WorkcellState)
def set_workcell_state(state: WorkcellState) -> WorkcellState:
    global CURRENT_STATE
    CURRENT_STATE = state
    return CURRENT_STATE


@app.post("/api/workcell/reset", response_model=WorkcellState)
def reset_workcell_state() -> WorkcellState:
    global CURRENT_STATE
    CURRENT_STATE = WorkcellState(**DEFAULT_STATE.model_dump())
    return CURRENT_STATE


@app.get("/api/mock/scenarios")
def list_mock_scenarios() -> dict[str, list[str]]:
    return {"scenarios": list(SCENARIOS.keys())}


@app.post("/api/mock/scenarios/{scenario_name}", response_model=WorkcellState)
def load_mock_scenario(scenario_name: str) -> WorkcellState:
    global CURRENT_STATE
    if scenario_name not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario_name}")
    CURRENT_STATE = WorkcellState(**SCENARIOS[scenario_name].model_dump())
    return CURRENT_STATE


@app.post("/api/question/answer", response_model=QuestionResponse)
def post_question_answer(payload: QuestionRequest) -> QuestionResponse:
    return answer_question(payload.question, payload.state)


@app.post("/api/speech/speak", response_model=SpeakResponse)
def speak(payload: SpeakRequest) -> SpeakResponse:
    return SpeakResponse(ok=True, engine="browser_tts_or_mock", text=payload.text)


@app.post("/api/voice/transcribe", response_model=TranscribeResponse)
def transcribe() -> TranscribeResponse:
    return TranscribeResponse(
        text="What will you do next?",
        note="Mock transcription endpoint. Replace this with real audio upload and speech-to-text later.",
    )

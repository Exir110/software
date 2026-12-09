from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

TaskStatus = Literal["待开始", "进行中", "已完成"]
Priority = Literal["高", "中", "低"]


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_\-\u4e00-\u9fa5]+$")
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="考研同学", min_length=1, max_length=64)


class LoginRequest(BaseModel):
    username: str
    password: str


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=64)


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class GoalIn(BaseModel):
    exam_date: date
    target_school: str = Field(default="", max_length=128)
    target_major: str = Field(default="", max_length=128)
    target_score: int = Field(default=380, ge=100, le=500)
    daily_minutes: int = Field(default=180, ge=30, le=720)


class GoalOut(GoalIn):
    days_remaining: int


class SubjectOut(BaseModel):
    id: int
    name: str
    code: str


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    code: str = Field(default="", max_length=16)


class KnowledgeOut(BaseModel):
    id: int
    owner_id: int | None = None
    is_custom: bool = False
    name: str
    subject_id: int
    subject: str
    chapter: str
    mastery: float
    trend: Literal["up", "down", "steady"]
    questions: int
    importance: int
    last_practiced_at: datetime | None = None


class KnowledgeCreate(BaseModel):
    subject_id: int
    name: str = Field(min_length=1, max_length=64)
    chapter: str = Field(default="", max_length=64)
    importance: int = Field(default=3, ge=1, le=5)
    difficulty: int = Field(default=3, ge=1, le=5)


class KnowledgeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    chapter: str | None = Field(default=None, max_length=64)
    importance: int | None = Field(default=None, ge=1, le=5)
    difficulty: int | None = Field(default=None, ge=1, le=5)


class TaskOut(BaseModel):
    id: int
    title: str
    subject_id: int
    subject: str
    knowledge_point_id: int | None = None
    knowledge_point: str | None = None
    category: str
    scheduled_date: date
    start_time: str
    duration_minutes: int
    status: str
    priority: str
    mastery: float | None = None
    started_at: datetime | None = None
    accumulated_minutes: int = 0
    elapsed_minutes: int = 0
    note: str = ""


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    subject_id: int
    knowledge_point_id: int | None = None
    scheduled_date: date | None = None
    start_time: str = "09:00"
    duration_minutes: int = Field(default=45, ge=5, le=480)
    priority: Priority = "中"
    note: str = Field(default="", max_length=1000)

    @field_validator("start_time")
    @classmethod
    def validate_start_time(cls, value: str) -> str:
        hours, sep, minutes = value.partition(":")
        if sep != ":" or not hours.isdigit() or not minutes.isdigit():
            raise ValueError("start_time must use HH:MM")
        if not (0 <= int(hours) <= 23 and 0 <= int(minutes) <= 59):
            raise ValueError("start_time is out of range")
        return f"{int(hours):02d}:{int(minutes):02d}"


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=128)
    subject_id: int | None = None
    knowledge_point_id: int | None = None
    status: TaskStatus | None = None
    priority: Priority | None = None
    note: str | None = Field(default=None, max_length=1000)
    start_time: str | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    scheduled_date: date | None = None

    @field_validator("start_time")
    @classmethod
    def validate_start_time(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return TaskCreate.validate_start_time(value)


class TaskBatchRequest(BaseModel):
    action: Literal["carry-over", "complete", "delete"]
    ids: list[int] = Field(min_length=1, max_length=100)


class TaskBatchOut(BaseModel):
    action: str
    affected: int
    tasks: list["TaskOut"] = []
    message: str


class TaskCompleteRequest(BaseModel):
    minutes: int | None = Field(default=None, ge=1, le=720)
    correct_count: int | None = Field(default=None, ge=0)
    total_count: int | None = Field(default=None, ge=0)
    self_rating: int = Field(default=3, ge=1, le=5)
    note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_counts(self):
        if self.correct_count is not None and self.total_count is not None:
            if self.correct_count > self.total_count:
                raise ValueError("correct_count cannot exceed total_count")
        return self


class PracticeRequest(BaseModel):
    minutes: int = Field(default=20, ge=1, le=720)
    correct_count: int = Field(ge=0)
    total_count: int = Field(ge=1)
    self_rating: int = Field(default=3, ge=1, le=5)
    note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_counts(self):
        if self.correct_count > self.total_count:
            raise ValueError("correct_count cannot exceed total_count")
        return self


class KnowledgeUpdateResult(BaseModel):
    knowledge: KnowledgeOut
    delta: float
    message: str


class TaskCompleteOut(BaseModel):
    task: TaskOut
    record_id: int
    knowledge: KnowledgeOut | None = None
    delta: float = 0.0
    message: str


class WrongQuestionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=256)
    subject_id: int
    knowledge_point_id: int | None = None
    source: str = Field(default="", max_length=64)
    error_type: str = Field(default="", max_length=64)
    analysis: str = Field(default="", max_length=2000)


class WrongQuestionOut(BaseModel):
    id: int
    title: str
    subject_id: int
    subject: str
    knowledge_point_id: int | None = None
    knowledge_point: str | None = None
    source: str
    error_type: str
    analysis: str
    status: str
    review_count: int
    next_review_at: datetime | None = None
    due: bool = False
    created_at: datetime


class WrongQuestionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=256)
    subject_id: int | None = None
    knowledge_point_id: int | None = None
    source: str | None = Field(default=None, max_length=64)
    status: Literal["待复习", "已掌握"] | None = None
    error_type: str | None = Field(default=None, max_length=64)
    analysis: str | None = Field(default=None, max_length=2000)


class WeeklyPoint(BaseModel):
    date: date
    day: str
    minutes: int


class DashboardOut(BaseModel):
    days_to_exam: int
    study_goal_minutes: int
    overdue_count: int = 0
    ai_provider: str = "local"
    today_minutes: int
    today_completed: int
    today_total: int
    completion_rate: int
    average_mastery: int
    streak_days: int
    tasks: list[TaskOut]
    weak_points: list[KnowledgeOut]
    weekly: list[WeeklyPoint]


class PlanRecommendation(BaseModel):
    task_id: int
    title: str
    priority: str
    score: float
    reason: str
    start_time: str
    duration_minutes: int = 0


class PlanResponse(BaseModel):
    message: str
    generated_at: datetime
    provider: str
    applied: bool
    recommendations: list[PlanRecommendation]
    deferred: list[PlanRecommendation] = []
    warnings: list[str] = []


class WrongAnalysisOut(BaseModel):
    question_id: int
    analysis: str
    suggestions: list[str]
    provider: str


class SummaryOut(BaseModel):
    summary: str
    provider: str
    generated_at: datetime


class WeeklyGoalOut(BaseModel):
    id: int
    title: str
    target_minutes: int
    status: Literal["待开始", "进行中", "已完成"]
    week_start: date
    progress: int = 0
    progress_text: str = ""
    auto: bool = False


class WeeklyGoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    target_minutes: int = Field(default=60, ge=10, le=1200)


class WeeklyGoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=128)
    target_minutes: int | None = Field(default=None, ge=10, le=1200)
    status: Literal["待开始", "进行中", "已完成"] | None = None


class PlanPhaseOut(BaseModel):
    index: int
    name: str
    start: date
    end: date
    status: Literal["done", "current", "upcoming"]
    completion_rate: int = 0


class PlanWeekOut(BaseModel):
    start: date
    end: date
    total_tasks: int
    completed_tasks: int
    completion_rate: int
    minutes: int
    study_days: int = 0
    avg_daily_tasks: float
    delta_week: int | None = None
    goals: list[WeeklyGoalOut]


class PlanOut(BaseModel):
    exam_date: date | None
    days_remaining: int
    target_school: str = ""
    target_major: str = ""
    target_score: int = 380
    daily_minutes: int = 180
    ai_provider: str = "local"
    phases: list[PlanPhaseOut]
    week: PlanWeekOut
    insight: str


class StudyRecordOut(BaseModel):
    id: int
    task_id: int | None = None
    task_title: str | None = None
    knowledge_point: str | None = None
    subject: str | None = None
    minutes: int
    correct_count: int
    total_count: int
    self_rating: int
    source: str = "manual"
    mastery_delta: float | None = None
    note: str
    created_at: datetime


class FocusSessionCreate(BaseModel):
    task_id: int | None = None
    planned_minutes: int = Field(ge=1, le=240)
    actual_minutes: int = Field(ge=1, le=240)
    started_at: datetime
    ended_at: datetime
    note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_times(self):
        if self.ended_at <= self.started_at:
            raise ValueError("ended_at must be after started_at")
        if self.actual_minutes > self.planned_minutes:
            raise ValueError("actual_minutes cannot exceed planned_minutes")
        return self


class FocusSessionOut(BaseModel):
    id: int
    task_id: int | None = None
    task_title: str | None = None
    planned_minutes: int
    actual_minutes: int
    started_at: datetime
    ended_at: datetime
    note: str
    created_at: datetime


class FocusStatsOut(BaseModel):
    today_sessions: int
    today_minutes: int
    week_sessions: int
    week_minutes: int
    total_sessions: int
    total_minutes: int


class CalendarDayOut(BaseModel):
    date: date
    minutes: int
    tasks_completed: int
    pomodoros: int
    studied: bool
    level: int
    badges: list[str] = []


class CalendarOut(BaseModel):
    month: str
    days: list[CalendarDayOut]


class WeeklyDayOut(BaseModel):
    date: date
    day: str
    minutes: int
    tasks_completed: int
    pomodoros: int


class WeeklyReportOut(BaseModel):
    week_start: date
    week_end: date
    total_minutes: int
    study_days: int
    tasks_completed: int
    tasks_total: int
    completion_rate: int
    pomodoros: int
    daily: list[WeeklyDayOut]
    weak_points: list[KnowledgeOut]
    due_wrong_count: int
    summary: str
    provider: str


class ReviewItemOut(BaseModel):
    kind: Literal["wrong", "knowledge", "task"]
    id: int
    title: str
    reason: str
    action: str


class ReviewQueueOut(BaseModel):
    wrong_count: int
    knowledge_count: int
    task_count: int
    items: list[ReviewItemOut]


class HeatmapDayOut(BaseModel):
    date: date
    minutes: int
    level: int


class HeatmapOut(BaseModel):
    days: list[HeatmapDayOut]
    total_minutes: int
    max_minutes: int


class AchievementOut(BaseModel):
    code: str
    name: str
    threshold_hours: int
    unlocked: bool
    progress: int


class AchievementsOut(BaseModel):
    total_minutes: int
    total_hours: float
    badges: list[AchievementOut]

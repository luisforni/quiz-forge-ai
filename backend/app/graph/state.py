from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

KnowledgeMode = Literal["rag", "direct", "hybrid"]


class Question(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    text: str
    topic_id: str
    context_chunks: list[str] = Field(default_factory=list)
    correct_answer: str = ""
    difficulty: str = "medium"


class Evaluation(BaseModel):
    question_id: str
    user_answer: str
    is_correct: bool
    score: float
    explanation: str
    extended_explanation: str = ""


class QuizState(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    topic_id: str = ""
    topic_name: str = ""
    num_questions: int = 5
    knowledge_mode: KnowledgeMode = "hybrid"
    language: str = "en"
    questions: list[Question] = Field(default_factory=list)
    current_question_index: int = 0
    evaluations: list[Evaluation] = Field(default_factory=list)
    current_user_answer: str = ""
    extend_requested: bool = False
    report: str = ""
    error: str = ""

    @property
    def current_question(self) -> Question | None:
        if self.current_question_index < len(self.questions):
            return self.questions[self.current_question_index]
        return None

    @property
    def is_finished(self) -> bool:
        return len(self.evaluations) >= self.num_questions

    @property
    def score_percent(self) -> float:
        if not self.evaluations:
            return 0.0
        return sum(e.score for e in self.evaluations) / len(self.evaluations) * 100

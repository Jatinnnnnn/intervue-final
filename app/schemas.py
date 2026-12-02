from typing import Literal
from pydantic import BaseModel, Field, EmailStr, ConfigDict

class Register(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
class Setup(BaseModel):
    role: Literal['Python Backend Developer','Frontend Developer','Software Engineer']
    difficulty: Literal['Beginner','Intermediate','Advanced'] = 'Beginner'
    interview_type: Literal['Mixed','Technical','HR'] = 'Mixed'
    resume_text: str = Field(min_length=30, max_length=20000)
    # Set when the browser uploaded a PDF: the server then uses its own stored copy of the text.
    resume_id: int | None = None
    consent: bool
class Answer(BaseModel):
    index: int = Field(ge=0, le=4)
    answer: str = Field(min_length=1, max_length=6000)
class QuestionSet(BaseModel):
    questions: list[str] = Field(min_length=5, max_length=5)
class Rubric(BaseModel):
    model_config = ConfigDict(extra='forbid')
    relevance: float = Field(ge=0, le=10)
    correctness: float = Field(ge=0, le=10)
    completeness: float = Field(ge=0, le=10)
    clarity: float = Field(ge=0, le=10)
class Evaluation(BaseModel):
    question_index: int = Field(ge=0, le=4)
    rubric: Rubric
    feedback: str = Field(min_length=1, max_length=4000)
    strengths: list[str] = Field(min_length=1, max_length=5)
    improvements: list[str] = Field(min_length=1, max_length=5)
    suggested_answer: str = Field(min_length=1, max_length=6000)
class EvaluationSet(BaseModel):
    evaluations: list[Evaluation] = Field(min_length=5, max_length=5)
    summary: str = Field(min_length=1, max_length=4000)
    next_steps: list[str] = Field(min_length=1, max_length=6)

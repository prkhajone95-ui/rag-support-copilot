from pydantic import BaseModel


class LoginRequest(BaseModel):
    email: str
    password: str


class ChatRequest(BaseModel):
    sessionId: str
    customerKey: str | None = None
    message: str


class DocCreateRequest(BaseModel):
    title: str
    category: str
    content: str


class FeedbackRequest(BaseModel):
    messageId: str
    rating: str
    comment: str | None = None


class EscalationStatusRequest(BaseModel):
    status: str
    claimedByAgentId: str | None = None


class EscalationReplyRequest(BaseModel):
    content: str


class DocSuggestionActionRequest(BaseModel):
    action: str


class AskMetricsRequest(BaseModel):
    question: str


class ToneCheckRequest(BaseModel):
    conversationId: str
    draftReply: str

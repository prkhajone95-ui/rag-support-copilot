import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IDMixin


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---- Enums (1:1 with prisma/schema.prisma) ----


class Role(str, enum.Enum):
    AGENT = "AGENT"
    ADMIN = "ADMIN"


class DocCategory(str, enum.Enum):
    BILLING = "BILLING"
    FEATURES = "FEATURES"
    TROUBLESHOOTING = "TROUBLESHOOTING"
    GENERAL = "GENERAL"


class DocStatus(str, enum.Enum):
    PENDING = "PENDING"
    INGESTING = "INGESTING"
    READY = "READY"
    ERROR = "ERROR"


class Channel(str, enum.Enum):
    WIDGET = "WIDGET"
    DEMO = "DEMO"


class ConvStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    BOT_RESOLVED = "BOT_RESOLVED"
    ESCALATED = "ESCALATED"
    AGENT_RESOLVED = "AGENT_RESOLVED"


class MsgRole(str, enum.Enum):
    USER = "USER"
    ASSISTANT = "ASSISTANT"
    AGENT = "AGENT"
    SYSTEM = "SYSTEM"


class EscalationReason(str, enum.Enum):
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    SENTIMENT = "SENTIMENT"
    EXPLICIT_REQUEST = "EXPLICIT_REQUEST"
    SENSITIVE_CANCELLATION = "SENSITIVE_CANCELLATION"
    SENSITIVE_BILLING_DISPUTE = "SENSITIVE_BILLING_DISPUTE"
    SENSITIVE_LEGAL = "SENSITIVE_LEGAL"


class EscalationStatus(str, enum.Enum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    RESOLVED = "RESOLVED"


class Rating(str, enum.Enum):
    UP = "UP"
    DOWN = "DOWN"


# ---- Models ----


class AgentUser(IDMixin, Base):
    __tablename__ = "agent_users"

    email: Mapped[str] = mapped_column(String, unique=True)
    password_hash: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    role: Mapped[Role] = mapped_column(SAEnum(Role), default=Role.AGENT)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    escalations: Mapped[list["Escalation"]] = relationship(back_populates="claimed_by_agent")


class Document(IDMixin, Base):
    __tablename__ = "documents"

    title: Mapped[str] = mapped_column(String)
    category: Mapped[DocCategory] = mapped_column(SAEnum(DocCategory))
    source_filename: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[DocStatus] = mapped_column(SAEnum(DocStatus), default=DocStatus.PENDING)
    version: Mapped[int] = mapped_column(Integer, default=1)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    chunks: Mapped[list["Chunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    suggestions_made: Mapped[list["DocSuggestion"]] = relationship(back_populates="created_doc")


class Chunk(IDMixin, Base):
    __tablename__ = "chunks"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    content: Mapped[str] = mapped_column(Text)
    section: Mapped[str] = mapped_column(String)
    order: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[str] = mapped_column(Text)  # JSON-serialized float array
    token_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    document: Mapped["Document"] = relationship(back_populates="chunks")


class Customer(IDMixin, Base):
    __tablename__ = "customers"

    name: Mapped[str] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, unique=True)
    plan: Mapped[str] = mapped_column(String)
    billing_status: Mapped[str] = mapped_column(String)
    signup_date: Mapped[datetime] = mapped_column(DateTime)
    last_invoice: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    tickets: Mapped[list["PastTicket"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="customer")


class PastTicket(IDMixin, Base):
    __tablename__ = "past_tickets"

    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    subject: Mapped[str] = mapped_column(String)
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    customer: Mapped["Customer"] = relationship(back_populates="tickets")


class Conversation(IDMixin, Base):
    __tablename__ = "conversations"

    session_id: Mapped[str] = mapped_column(String, unique=True)
    channel: Mapped[Channel] = mapped_column(SAEnum(Channel), default=Channel.WIDGET)
    status: Mapped[ConvStatus] = mapped_column(SAEnum(ConvStatus), default=ConvStatus.ACTIVE)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolution_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    customer: Mapped["Customer | None"] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")
    escalation: Mapped["Escalation | None"] = relationship(back_populates="conversation", uselist=False)


class Message(IDMixin, Base):
    __tablename__ = "messages"

    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    role: Mapped[MsgRole] = mapped_column(SAEnum(MsgRole))
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String, nullable=True)
    frustration_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    tool_calls: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")
    feedback: Mapped["Feedback | None"] = relationship(back_populates="message", uselist=False)


class Escalation(IDMixin, Base):
    __tablename__ = "escalations"

    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), unique=True)
    reason: Mapped[EscalationReason] = mapped_column(SAEnum(EscalationReason))
    reason_detail: Mapped[str] = mapped_column(Text)
    transcript_snapshot: Mapped[str] = mapped_column(Text)
    retrieved_sources: Mapped[str] = mapped_column(Text)
    suggested_reply: Mapped[str] = mapped_column(Text)
    suppressed_answer: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[EscalationStatus] = mapped_column(SAEnum(EscalationStatus), default=EscalationStatus.PENDING)
    claimed_by_agent_id: Mapped[str | None] = mapped_column(ForeignKey("agent_users.id"), nullable=True)
    slack_notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="escalation")
    claimed_by_agent: Mapped["AgentUser | None"] = relationship(back_populates="escalations")


class Feedback(IDMixin, Base):
    __tablename__ = "feedback"

    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), unique=True)
    rating: Mapped[Rating] = mapped_column(SAEnum(Rating))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    flagged_for_review: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    message: Mapped["Message"] = relationship(back_populates="feedback")


class DocSuggestion(IDMixin, Base):
    __tablename__ = "doc_suggestions"

    title: Mapped[str] = mapped_column(String)
    category: Mapped[DocCategory] = mapped_column(SAEnum(DocCategory))
    draft_body: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    evidence_ids: Mapped[str] = mapped_column(Text)  # JSON array of source ids
    status: Mapped[str] = mapped_column(String, default="pending")
    created_doc_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    created_doc: Mapped["Document | None"] = relationship(back_populates="suggestions_made")

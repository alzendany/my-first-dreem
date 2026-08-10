from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, ForeignKey,
    CheckConstraint, func
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates

class Base(DeclarativeBase):
    pass

class Source(Base):
    __tablename__ = 'sources'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    author: Mapped[str] = mapped_column(String, nullable=False)
    institution: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    publisher: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    publication_type: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    language: Mapped[str] = mapped_column(String, nullable=False, server_default='Arabic', default='Arabic')
    url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    physical_reference: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    reliability_classification: Mapped[str] = mapped_column(
        String,
        CheckConstraint("reliability_classification IN ('HIGH', 'MEDIUM', 'LOW', 'UNVERIFIED')"),
        nullable=False,
        default='UNVERIFIED'
    )
    verification_status: Mapped[str] = mapped_column(
        String,
        CheckConstraint("verification_status IN ('VERIFIED', 'UNDER_REVIEW', 'UNVERIFIED')"),
        nullable=False,
        default='UNVERIFIED'
    )
    notes: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Relationships
    customs_direct: Mapped[List["Custom"]] = relationship(
        "Custom",
        back_populates="source_direct",
        foreign_keys="[Custom.source_id]"
    )
    custom_associations: Mapped[List["CustomSource"]] = relationship(
        "CustomSource",
        back_populates="source",
        cascade="all, delete-orphan"
    )

    @validates('reliability_classification')
    def validate_reliability(self, key, value):
        allowed = {'HIGH', 'MEDIUM', 'LOW', 'UNVERIFIED'}
        if value not in allowed:
            raise ValueError(f"Invalid reliability_classification: {value}. Must be one of {allowed}")
        return value

    @validates('verification_status')
    def validate_verification(self, key, value):
        allowed = {'VERIFIED', 'UNDER_REVIEW', 'UNVERIFIED'}
        if value not in allowed:
            raise ValueError(f"Invalid verification_status: {value}. Must be one of {allowed}")
        return value


class Custom(Base):
    __tablename__ = 'customs'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[Optional[int]] = mapped_column(ForeignKey('sources.id', ondelete='SET NULL'), nullable=True, index=True)
    geo_scope_id: Mapped[Optional[int]] = mapped_column(ForeignKey('geographical_scopes.id'), nullable=True, index=True)
    reference_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    description: Mapped[str] = mapped_column(String, nullable=False)
    conditions_of_application: Mapped[str] = mapped_column(String, nullable=False)
    agreement_level: Mapped[str] = mapped_column(String, nullable=False)
    documentation_notes: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    evidence_level: Mapped[str] = mapped_column(
        String,
        CheckConstraint("evidence_level IN ('VERIFIED', 'SUPPORTED', 'LOCAL_PRACTICE', 'UNDER_REVIEW', 'DISPUTED', 'UNVERIFIED', 'DEMO', 'ARCHIVED')"),
        nullable=False
    )
    historical_period: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    documentation_confidence: Mapped[float] = mapped_column(
        Float,
        CheckConstraint("documentation_confidence >= 0.0 AND documentation_confidence <= 1.0"),
        nullable=False,
        default=1.0
    )
    reviewer: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    review_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    conflicting_sources: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    legal_classification: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    religious_classification: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Relationships
    source_direct: Mapped[Optional["Source"]] = relationship(
        "Source",
        back_populates="customs_direct",
        foreign_keys=[source_id]
    )
    geo_scope: Mapped[Optional["GeographicalScope"]] = relationship(
        "GeographicalScope",
        back_populates="customs"
    )
    source_associations: Mapped[List["CustomSource"]] = relationship(
        "CustomSource",
        back_populates="custom",
        cascade="all, delete-orphan"
    )
    rules: Mapped[List["Rule"]] = relationship(
        "Rule",
        back_populates="custom",
        cascade="all, delete-orphan"
    )
    exceptions: Mapped[List["ExceptionModel"]] = relationship(
        "ExceptionModel",
        back_populates="custom",
        cascade="all, delete-orphan"
    )

    @validates('evidence_level')
    def validate_evidence_level(self, key, value):
        allowed = {
            'VERIFIED', 'SUPPORTED', 'LOCAL_PRACTICE', 'UNDER_REVIEW',
            'DISPUTED', 'UNVERIFIED', 'DEMO', 'ARCHIVED'
        }
        if value not in allowed:
            raise ValueError(f"Invalid evidence_level: {value}. Must be one of {allowed}")
        return value

    @validates('documentation_confidence')
    def validate_confidence(self, key, value):
        if value is None:
            raise ValueError("documentation_confidence cannot be None")
        val = float(value)
        if val < 0.0 or val > 1.0:
            raise ValueError(f"documentation_confidence must be between 0.0 and 1.0. Got: {value}")
        return val


class CustomSource(Base):
    __tablename__ = 'custom_sources'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    custom_id: Mapped[int] = mapped_column(ForeignKey('customs.id', ondelete='CASCADE'), nullable=False, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey('sources.id', ondelete='CASCADE'), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(
        String,
        CheckConstraint("relationship_type IN ('PRIMARY', 'SUPPORTING', 'CONFLICTING', 'HISTORICAL', 'SECONDARY')"),
        nullable=False
    )
    page_section: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    reference_locator: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Relationships
    custom: Mapped["Custom"] = relationship("Custom", back_populates="source_associations")
    source: Mapped["Source"] = relationship("Source", back_populates="custom_associations")

    @validates('relationship_type')
    def validate_relationship_type(self, key, value):
        allowed = {'PRIMARY', 'SUPPORTING', 'CONFLICTING', 'HISTORICAL', 'SECONDARY'}
        if value not in allowed:
            raise ValueError(f"Invalid relationship_type: {value}. Must be one of {allowed}")
        return value


class Rule(Base):
    __tablename__ = 'rules'

    id: Mapped[str] = mapped_column(String, primary_key=True)
    custom_id: Mapped[int] = mapped_column(ForeignKey('customs.id', ondelete='CASCADE'), nullable=False, index=True)
    logic_json: Mapped[str] = mapped_column(String, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default='1')

    # Relationships
    custom: Mapped["Custom"] = relationship("Custom", back_populates="rules")
    triggered_rules: Mapped[List["TriggeredRule"]] = relationship("TriggeredRule", back_populates="rule")


class ExceptionModel(Base):
    __tablename__ = 'exceptions'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    custom_id: Mapped[int] = mapped_column(ForeignKey('customs.id', ondelete='CASCADE'), nullable=False, index=True)
    exception_desc: Mapped[str] = mapped_column(String, nullable=False)
    logic_override: Mapped[str] = mapped_column(String, nullable=False)

    # Relationships
    custom: Mapped["Custom"] = relationship("Custom", back_populates="exceptions")


class GeographicalScope(Base):
    __tablename__ = 'geographical_scopes'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('geographical_scopes.id', ondelete='CASCADE'),
        nullable=True,
        index=True
    )

    # Relationships
    parent: Mapped[Optional["GeographicalScope"]] = relationship(
        "GeographicalScope",
        remote_side=[id],
        back_populates="children"
    )
    children: Mapped[List["GeographicalScope"]] = relationship(
        "GeographicalScope",
        back_populates="parent",
        cascade="all, delete-orphan"
    )
    communities: Mapped[List["Community"]] = relationship("Community", back_populates="scope")
    customs: Mapped[List["Custom"]] = relationship("Custom", back_populates="geo_scope")


class Community(Base):
    __tablename__ = 'communities'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    scope_id: Mapped[Optional[int]] = mapped_column(ForeignKey('geographical_scopes.id'), nullable=True, index=True)

    # Relationships
    scope: Mapped[Optional["GeographicalScope"]] = relationship("GeographicalScope", back_populates="communities")
    consultations: Mapped[List["Consultation"]] = relationship("Consultation", back_populates="community")


class CaseType(Base):
    __tablename__ = 'case_types'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name_ar: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Relationships
    consultations: Mapped[List["Consultation"]] = relationship("Consultation", back_populates="case_type")


class Consultation(Base):
    __tablename__ = 'consultations'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_type_id: Mapped[Optional[int]] = mapped_column(ForeignKey('case_types.id'), nullable=True, index=True)
    community_id: Mapped[Optional[int]] = mapped_column(ForeignKey('communities.id'), nullable=True, index=True)
    location_desc: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    parties_summary: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    severity: Mapped[Optional[str]] = mapped_column(
        String,
        CheckConstraint("severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')"),
        nullable=True
    )
    danger_level: Mapped[Optional[str]] = mapped_column(
        String,
        CheckConstraint("danger_level IN ('SAFE', 'RISK_OF_COERCION', 'CRIMINAL', 'LIFE_THREAT')"),
        nullable=True
    )
    mediator_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    urgency: Mapped[Optional[str]] = mapped_column(
        String,
        CheckConstraint("urgency IN ('ROUTINE', 'URGENT', 'IMMEDIATE')"),
        nullable=True
    )
    kb_version_used: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    # Relationships
    case_type: Mapped[Optional["CaseType"]] = relationship("CaseType", back_populates="consultations")
    community: Mapped[Optional["Community"]] = relationship("Community", back_populates="consultations")
    answers: Mapped[List["ConsultationAnswer"]] = relationship("ConsultationAnswer", back_populates="consultation", cascade="all, delete-orphan")
    inference_results: Mapped[List["InferenceResult"]] = relationship("InferenceResult", back_populates="consultation", cascade="all, delete-orphan")
    triggered_rules: Mapped[List["TriggeredRule"]] = relationship("TriggeredRule", back_populates="consultation", cascade="all, delete-orphan")
    recommendations: Mapped[List["Recommendation"]] = relationship("Recommendation", back_populates="consultation", cascade="all, delete-orphan")

    @validates('severity')
    def validate_severity(self, key, value):
        if value is not None:
            allowed = {'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'}
            if value not in allowed:
                raise ValueError(f"Invalid severity: {value}. Must be one of {allowed}")
        return value

    @validates('danger_level')
    def validate_danger_level(self, key, value):
        if value is not None:
            allowed = {'SAFE', 'RISK_OF_COERCION', 'CRIMINAL', 'LIFE_THREAT'}
            if value not in allowed:
                raise ValueError(f"Invalid danger_level: {value}. Must be one of {allowed}")
        return value

    @validates('urgency')
    def validate_urgency(self, key, value):
        if value is not None:
            allowed = {'ROUTINE', 'URGENT', 'IMMEDIATE'}
            if value not in allowed:
                raise ValueError(f"Invalid urgency: {value}. Must be one of {allowed}")
        return value


class ConsultationAnswer(Base):
    __tablename__ = 'consultation_answers'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey('consultations.id', ondelete='CASCADE'), nullable=False, index=True)
    question_key: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[str] = mapped_column(String, nullable=False)

    # Relationships
    consultation: Mapped["Consultation"] = relationship("Consultation", back_populates="answers")


class InferenceResult(Base):
    __tablename__ = 'inference_results'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey('consultations.id', ondelete='CASCADE'), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    # Relationships
    consultation: Mapped["Consultation"] = relationship("Consultation", back_populates="inference_results")


class TriggeredRule(Base):
    __tablename__ = 'triggered_rules'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey('consultations.id', ondelete='CASCADE'), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(ForeignKey('rules.id'), nullable=False, index=True)
    explanation_ar: Mapped[str] = mapped_column(String, nullable=False)

    # Relationships
    consultation: Mapped["Consultation"] = relationship("Consultation", back_populates="triggered_rules")
    rule: Mapped["Rule"] = relationship("Rule", back_populates="triggered_rules")
    recommendations: Mapped[List["Recommendation"]] = relationship("Recommendation", back_populates="triggered_rule", cascade="all, delete-orphan")


class Recommendation(Base):
    __tablename__ = 'recommendations'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey('consultations.id', ondelete='CASCADE'), nullable=False, index=True)
    triggered_rule_id: Mapped[int] = mapped_column(ForeignKey('triggered_rules.id'), nullable=False, index=True)
    recommendation_text: Mapped[str] = mapped_column(String, nullable=False)

    # Relationships
    consultation: Mapped["Consultation"] = relationship("Consultation", back_populates="recommendations")
    triggered_rule: Mapped["TriggeredRule"] = relationship("TriggeredRule", back_populates="recommendations")


class KnowledgeVersion(Base):
    __tablename__ = 'knowledge_versions'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    semver: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    released_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    metadata_json: Mapped[Optional[str]] = mapped_column(String, nullable=True)


class AuditLog(Base):
    __tablename__ = 'audit_logs'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    action: Mapped[str] = mapped_column(String, nullable=False)
    detail_payload: Mapped[str] = mapped_column(String, nullable=False)

import os
from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey, Boolean, Float
from sqlalchemy.sql import func
from app.core.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    summary = Column(String)
    skills = Column(JSON)  # List of skill strings
    experience_years = Column(Float)
    education_level = Column(String)  # none / bachelor / master / phd
    location_preference = Column(String)
    remote_preference = Column(Boolean, default=False)
    target_roles = Column(JSON)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    external_id = Column(String, index=True, nullable=True)
    title = Column(String, index=True)
    company = Column(String, index=True)
    location = Column(String)
    remote = Column(Boolean, default=False)
    description = Column(String)
    url = Column(String)
    salary_range = Column(String)
    posted_at = Column(DateTime)
    source = Column(String, default="manual")  # manual, json_feed, LinkedIn, Indeed, etc.
    raw_data = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class Application(Base):
    __tablename__ = "applications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    job_id = Column(Integer, ForeignKey("jobs.id"))
    status = Column(String, default="INTERESTED")  # INTERESTED, APPLIED, INTERVIEWING, etc.
    notes = Column(String)
    applied_at = Column(DateTime)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

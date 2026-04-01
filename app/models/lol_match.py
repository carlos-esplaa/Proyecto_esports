from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class LoLMatch(Base):
    __tablename__ = "lol_matches"

    match_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    date: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    patch: Mapped[str | None] = mapped_column(String(16), nullable=True)
    game_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    queue_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    participants: Mapped[list["LoLMatchParticipant"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    drafts: Mapped[list["LoLDraft"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class LoLMatchParticipant(Base):
    __tablename__ = "lol_match_participants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("lol_matches.match_id"))
    puuid: Mapped[str] = mapped_column(String(128))
    team_id_game: Mapped[int] = mapped_column(Integer)  # 100=blue, 200=red
    champion: Mapped[str] = mapped_column(String(32))
    champion_id: Mapped[int] = mapped_column(Integer)
    role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    lane: Mapped[str | None] = mapped_column(String(16), nullable=True)
    win: Mapped[bool] = mapped_column(Boolean)
    kills: Mapped[int] = mapped_column(Integer, default=0)
    deaths: Mapped[int] = mapped_column(Integer, default=0)
    assists: Mapped[int] = mapped_column(Integer, default=0)
    gold_earned: Mapped[float] = mapped_column(Float, default=0)
    total_damage_dealt: Mapped[float] = mapped_column(Float, default=0)
    vision_score: Mapped[float] = mapped_column(Float, default=0)

    match: Mapped["LoLMatch"] = relationship(back_populates="participants")
    build: Mapped["LoLBuild | None"] = relationship(
        back_populates="participant", uselist=False, cascade="all, delete-orphan"
    )


class LoLDraft(Base):
    __tablename__ = "lol_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("lol_matches.match_id"))
    team_id_game: Mapped[int] = mapped_column(Integer)  # 100=blue, 200=red
    pick_order: Mapped[int] = mapped_column(Integer)
    champion: Mapped[str] = mapped_column(String(32))
    champion_id: Mapped[int] = mapped_column(Integer)
    action_type: Mapped[str] = mapped_column(String(8))  # "pick" or "ban"

    match: Mapped["LoLMatch"] = relationship(back_populates="drafts")


class LoLBuild(Base):
    __tablename__ = "lol_builds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("lol_match_participants.id"), unique=True
    )
    items_json: Mapped[str] = mapped_column(Text, default="[]")
    runes_json: Mapped[str] = mapped_column(Text, default="{}")
    summoner_spells: Mapped[str | None] = mapped_column(String(64), nullable=True)

    participant: Mapped["LoLMatchParticipant"] = relationship(back_populates="build")

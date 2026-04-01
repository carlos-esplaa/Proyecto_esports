from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class ValMatch(Base):
    __tablename__ = "val_matches"

    match_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    date: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    map_name: Mapped[str | None] = mapped_column(String(32), nullable=True)
    game_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rounds_played: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rounds_won_team_blue: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rounds_won_team_red: Mapped[int | None] = mapped_column(Integer, nullable=True)

    participants: Mapped[list["ValMatchParticipant"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class ValMatchParticipant(Base):
    __tablename__ = "val_match_participants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(ForeignKey("val_matches.match_id"))
    puuid: Mapped[str] = mapped_column(String(128))
    team_id_game: Mapped[str] = mapped_column(String(16))  # "Blue" / "Red"
    agent: Mapped[str] = mapped_column(String(32))
    win: Mapped[bool] = mapped_column(Boolean)
    kills: Mapped[int] = mapped_column(Integer, default=0)
    deaths: Mapped[int] = mapped_column(Integer, default=0)
    assists: Mapped[int] = mapped_column(Integer, default=0)
    average_combat_score: Mapped[float] = mapped_column(Float, default=0)
    rounds_played: Mapped[int] = mapped_column(Integer, default=0)

    match: Mapped["ValMatch"] = relationship(back_populates="participants")

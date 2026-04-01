from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class Team(Base):
    __tablename__ = "teams"

    team_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    region: Mapped[str] = mapped_column(String(32), nullable=True)
    league: Mapped[str] = mapped_column(String(64), nullable=True)

    players: Mapped[list["Player"]] = relationship(back_populates="team")

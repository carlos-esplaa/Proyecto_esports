from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class Player(Base):
    __tablename__ = "players"

    puuid: Mapped[str] = mapped_column(String(128), primary_key=True)
    riot_id: Mapped[str] = mapped_column(String(64))
    tag_line: Mapped[str] = mapped_column(String(16), nullable=True)
    team_id: Mapped[str | None] = mapped_column(
        ForeignKey("teams.team_id"), nullable=True
    )
    role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    region: Mapped[str] = mapped_column(String(32), default="europe")

    team: Mapped["Team | None"] = relationship(back_populates="players")

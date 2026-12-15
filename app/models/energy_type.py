from sqlalchemy import Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class EnergyType(db.Model):
    __tablename__ = "energy_types"  # SQL Server: [dbo].[tabСправВидыЭнергии]

    # SQL Server: [КодВидаЭнергии]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(50))  # [НазваниеВидаЭнергии]

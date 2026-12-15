from sqlalchemy import Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Organization(db.Model):
    __tablename__ = "organizations"  # SQL Server: [dbo].[tabСправОрганизаций]

    # SQL Server: [КодОрганизации]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))  # [Название]

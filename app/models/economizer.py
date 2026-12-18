from decimal import Decimal

from sqlalchemy import Identity, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class EconomizerModel(db.Model):
    __tablename__ = "economizer_models"  # SQL Server: [dbo].[tabСправЭкономайзеры]

    # SQL Server: [КодМарки]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)  # [Марка]
    power: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)  # [Мощность]

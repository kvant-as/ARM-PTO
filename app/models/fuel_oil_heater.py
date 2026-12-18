from decimal import Decimal

from sqlalchemy import Identity, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class FuelOilHeaterModel(db.Model):
    __tablename__ = "fuel_oil_heater_models"  # SQL Server: [dbo].[tabСправМазутПодогр]

    # SQL Server: [КодМарки]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)  # [Марка]
    power: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)  # [Мощность]

from sqlalchemy import Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class MeasurementUnit(db.Model):
    __tablename__ = "measurement_units"  # SQL Server: [dbo].[tabСправЕдИзм]

    # SQL Server: [КодЕдИзм]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # [Наименование]
    year: Mapped[int | None] = mapped_column()  # [_Year]

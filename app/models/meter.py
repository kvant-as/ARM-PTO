from datetime import datetime

from sqlalchemy import ForeignKey, Identity
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Meter(db.Model):
    __tablename__ = "meters"  # SQL Server: [dbo].[tabПриборыУчета]

    # SQL Server: [Код]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    boiler_house_id: Mapped[int] = mapped_column(ForeignKey("boiler_houses.id"))  # [КодКотел]
    meter_model_id: Mapped[int] = mapped_column(ForeignKey("meter_models.id"))  # [КодМарки]
    verified_at: Mapped[datetime | None] = mapped_column()  # [ДатаПоверки]
    quantity: Mapped[int] = mapped_column(nullable=False)  # [Колво]

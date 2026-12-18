from decimal import Decimal

from sqlalchemy import ForeignKey, Identity, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Pump(db.Model):
    __tablename__ = "pumps"  # SQL Server: [dbo].[tabНасосы]

    # SQL Server: [КодНасос]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    boiler_house_id: Mapped[int] = mapped_column(ForeignKey("boiler_houses.id"))  # [КодКотел]
    pump_model_id: Mapped[int] = mapped_column(ForeignKey("pump_models.id"))  # [КодМарки]
    pump_type_id: Mapped[int] = mapped_column(ForeignKey("pump_types.id"))  # [КодТипаНасоса]
    installed_power: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))  # [УстМощность]
    pump_count: Mapped[int | None] = mapped_column()  # [КолвоНасосов]
    has_drive: Mapped[bool | None] = mapped_column()  # [Привод]
    drive_count: Mapped[int | None] = mapped_column()  # [КолвоПриводов]

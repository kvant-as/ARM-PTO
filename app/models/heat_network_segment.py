from decimal import Decimal

from sqlalchemy import ForeignKey, Identity, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class HeatNetworkSegment(db.Model):
    __tablename__ = "heat_network_segments"  # SQL Server: [dbo].[tabТеплотрасса]

    # SQL Server: [КодУчастка]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    boiler_house_id: Mapped[int] = mapped_column(ForeignKey("boiler_houses.id"))  # [КодКотел]
    number: Mapped[str | None] = mapped_column(String(300))  # [Номер]
    length: Mapped[Decimal | None] = mapped_column(Numeric(9, 1))  # [Длина]
    pipe_diameter: Mapped[Decimal | None] = mapped_column(Numeric(9, 1))  # [ДиамТруб]

    # SQL Server: [КодТипаПрокладки]
    installation_type_id: Mapped[int | None] = mapped_column(ForeignKey("installation_types.id"))
    # SQL Server: [КодТипаИзоляции]
    insulation_type_id: Mapped[int | None] = mapped_column(ForeignKey("insulation_types.id"))

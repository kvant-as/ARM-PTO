from decimal import Decimal

from sqlalchemy import ForeignKey, Identity, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class EnergyResourceType(db.Model):
    __tablename__ = "energy_resource_types"  # SQL Server: [dbo].[tabСправВидыТЭР]

    # SQL Server: [КодВидаТЭР]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))  # [НаимВидаТЭР]
    unit: Mapped[str] = mapped_column(String(50))  # [ЕдИзмТЭР]
    coal_equivalent_factor: Mapped[Decimal] = mapped_column(Numeric(18, 9))  # [КоэфПереводаВтут]
    standard_unit: Mapped[str] = mapped_column(String(50))  # [ЕдИзмТЭРСтандарт]
    # SQL Server: [КоэфПереводаВстандарт]
    standard_unit_conversion_factor: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    is_boiler_furnace_fuel: Mapped[bool] = mapped_column()  # [КотельноПечное]
    is_local: Mapped[bool] = mapped_column()  # [Местное]
    # SQL Server: [ВидЭнергии]
    energy_type_id: Mapped[int | None] = mapped_column(ForeignKey("energy_types.id"))
    sort_order: Mapped[int | None] = mapped_column()  # [Npp]

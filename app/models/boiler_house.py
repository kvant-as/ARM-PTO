from decimal import Decimal

from sqlalchemy import ForeignKey, Identity, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class BoilerHouse(db.Model):
    __tablename__ = "boiler_houses"  # SQL Server: [dbo].[tabМодКотельные]

    # SQL Server: [КодКотел]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    enterprise_id: Mapped[int] = mapped_column(ForeignKey("enterprises.id"))  # [КодПредпр]
    name: Mapped[str] = mapped_column(String(100), nullable=False)  # [Наименование]
    address: Mapped[str | None] = mapped_column(String(100))  # [Адрес]
    registration_number: Mapped[str | None] = mapped_column(String(20))  # [РегистрНомер]
    heat_output: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))  # [ПроизводитТЭ]

    # SQL Server: [КодМаркиВодонагр]
    water_heater_model_id: Mapped[int | None] = mapped_column(ForeignKey("water_heater_models.id"))
    # SQL Server: [КодМаркиЭкономайзер]
    economizer_model_id: Mapped[int | None] = mapped_column(ForeignKey("economizer_models.id"))
    # SQL Server: [КодМаркиДеаратор]
    deaerator_model_id: Mapped[int | None] = mapped_column(ForeignKey("deaerator_models.id"))
    # SQL Server: [КодМаркиПодогр]
    fuel_oil_heater_model_id: Mapped[int | None] = mapped_column(
        ForeignKey("fuel_oil_heater_models.id")
    )

    meters_heat_for_heating: Mapped[bool | None] = mapped_column()  # [УчетТЭНаТеплоснаб]
    meters_heat_for_hot_water: Mapped[bool | None] = mapped_column()  # [УчетТЭНаГорВодоснаб]
    # SQL Server: [КодМаркиРегулятора]
    combustion_controller_model_id: Mapped[int | None] = mapped_column(
        ForeignKey("combustion_controller_models.id")
    )
    # SQL Server: [КодМестаУстановки]
    installation_location_id: Mapped[int | None] = mapped_column(
        ForeignKey("installation_locations.id")
    )
    # SQL Server: [КодМаркиВодСист]
    water_treatment_system_model_id: Mapped[int | None] = mapped_column(
        ForeignKey("water_treatment_system_models.id")
    )
    notes: Mapped[str | None] = mapped_column(Text)  # [Примечание]
    is_mini_chp: Mapped[bool | None] = mapped_column()  # [МиниТЭЦ]
    electricity_output: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))  # [ПроизводитЭЭ]
    # SQL Server: [ПрисоедТеплНагр]
    connected_heat_load: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

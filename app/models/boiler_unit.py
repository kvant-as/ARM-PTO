from decimal import Decimal

from sqlalchemy import ForeignKey, Identity, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class BoilerUnit(db.Model):
    __tablename__ = "boiler_units"  # SQL Server: [dbo].[tabКотлоагрегаты]

    # SQL Server: [КодКотлоагрегата]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    boiler_house_id: Mapped[int] = mapped_column(ForeignKey("boiler_houses.id"))  # [КодКотел]
    boiler_type_id: Mapped[int] = mapped_column(ForeignKey("boiler_types.id"))  # [КодТипа]
    boiler_model_id: Mapped[int] = mapped_column(ForeignKey("boiler_models.id"))  # [КодМарки]
    inventory_number: Mapped[str | None] = mapped_column(String(50))  # [ИнвНомер]
    registration_number: Mapped[str | None] = mapped_column(String(50))  # [РегНомер]
    # SQL Server: [ЕдИзмМощностьТЭ]
    thermal_power_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("measurement_units.id", name="fk_boiler_units_thermal_power_unit_id")
    )
    rated_thermal_power: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))  # [НомМощностьТЭ]
    # SQL Server: [КодГорелки]
    burner_id: Mapped[int | None] = mapped_column(
        ForeignKey("burner_models.id", name="fk_boiler_units_burner_id")
    )
    # SQL Server: [КПД_Осн_ТЭ]
    primary_thermal_efficiency: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    # SQL Server: [КПД_Рез_ТЭ]
    backup_thermal_efficiency: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    # SQL Server: [ЕдИзмМощностьЭЭ]
    electrical_power_unit_id: Mapped[int | None] = mapped_column(
        ForeignKey("measurement_units.id", name="fk_boiler_units_electrical_power_unit_id")
    )
    # SQL Server: [НомМощностьЭЭ]
    rated_electrical_power: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    # SQL Server: [КПД_Осн_ЭЭ]
    primary_electrical_efficiency: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    # SQL Server: [КПД_Рез_ЭЭ]
    backup_electrical_efficiency: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    commissioning_year: Mapped[int | None] = mapped_column()  # [ГодВвода]

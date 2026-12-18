from sqlalchemy import ForeignKey, Identity
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class BoilerFuel(db.Model):
    __tablename__ = "boiler_fuels"  # SQL Server: [dbo].[tabИспВидыТоплива]

    # SQL Server: [КодИспВида]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    # SQL Server: [КодКотлоагрегата]
    boiler_unit_id: Mapped[int] = mapped_column(ForeignKey("boiler_units.id"))
    # SQL Server: [КодВидаТоплива]
    fuel_type_id: Mapped[int] = mapped_column(ForeignKey("energy_resource_types.id"))
    is_primary: Mapped[bool] = mapped_column()  # [Основной]

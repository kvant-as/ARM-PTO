from datetime import datetime

from sqlalchemy import ForeignKey, Identity
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class BoilerFlush(db.Model):
    __tablename__ = "boiler_flushes"  # SQL Server: [dbo].[tabПромывки]

    # SQL Server: [КодПромывки]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    # SQL Server: [КодКотлоагрегата]
    boiler_unit_id: Mapped[int] = mapped_column(ForeignKey("boiler_units.id"))
    # SQL Server: [КодОрганизации]
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    flushed_at: Mapped[datetime] = mapped_column()  # [ДатаПромывки]
    reagent_id: Mapped[int] = mapped_column(ForeignKey("reagents.id"))  # [КодРеагента]
    is_boiler_flush: Mapped[bool] = mapped_column()  # [ПромывкаКотла]

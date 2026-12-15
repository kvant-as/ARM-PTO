from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Identity, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class BoilerPerformanceTest(db.Model):
    __tablename__ = "boiler_performance_tests"  # SQL Server: [dbo].[tabРНИ]

    # SQL Server: [КодРНИ]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    # SQL Server: [КодКотлоагрегата]
    boiler_unit_id: Mapped[int] = mapped_column(ForeignKey("boiler_units.id"))
    # SQL Server: [КодОрганизации]
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    conducted_at: Mapped[datetime] = mapped_column()  # [ДатаПроведения]
    test_fuel_consumption: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # [РасходТопливаРНИ]
    actual_fuel_consumption: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # [ФактическийРасход]
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))  # [IdDoc]

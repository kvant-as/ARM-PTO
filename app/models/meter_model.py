from sqlalchemy import ForeignKey, Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class MeterModel(db.Model):
    __tablename__ = "meter_models"  # SQL Server: [dbo].[tabСправПриборыУчета]

    # SQL Server: [КодМарки]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)  # [Марка]
    meter_type_id: Mapped[int] = mapped_column(ForeignKey("meter_types.id"))  # [КодВида]

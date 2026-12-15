from sqlalchemy import Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class MeterType(db.Model):
    __tablename__ = "meter_types"  # SQL Server: [dbo].[tabСправВидыПриборовУчета]

    # SQL Server: [КодВида]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)  # [НазваниеВида]

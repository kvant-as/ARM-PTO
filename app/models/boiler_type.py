from sqlalchemy import Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class BoilerType(db.Model):
    __tablename__ = "boiler_types"  # SQL Server: [dbo].[tabСправТипыКотлов]

    # SQL Server: [КодТипаКотла]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))  # [НазвТипаКотла]

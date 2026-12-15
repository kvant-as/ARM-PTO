from sqlalchemy import Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class InstallationLocation(db.Model):
    __tablename__ = "installation_locations"  # SQL Server: [dbo].[tabСправМестУст]

    # SQL Server: [КодМестаУстановки]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # [НазваниеМеста]

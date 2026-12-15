from sqlalchemy import Identity, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Document(db.Model):
    __tablename__ = "documents"  # SQL Server: [dbo].[tabDocuments]

    # SQL Server: [IdDoc]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)  # [Doc]

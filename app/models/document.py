from sqlalchemy import Identity, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Document(db.Model):
    __tablename__ = "documents"  # SQL Server: [dbo].[tabDocuments]

    # SQL Server: [IdDoc]
    id: Mapped[int] = mapped_column(Identity(start=1, increment=1), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)  # [Doc]
    filename: Mapped[str | None] = mapped_column(String(255), info={"read_only": True})
    mime_type: Mapped[str | None] = mapped_column(String(255), info={"read_only": True})

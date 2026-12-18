from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Agency(db.Model):
    __tablename__ = "agencies"  # SQL Server: [dbo].[tabЦПТЭР_СправВедомств]

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # [КодВедомства]
    number: Mapped[int] = mapped_column()  # [Номер]
    name: Mapped[str] = mapped_column(String(100))  # [ПолноеНазвание]
    short_name: Mapped[str | None] = mapped_column(String(100))  # [КраткоеНазвание]
    use_short_name: Mapped[bool] = mapped_column()  # [ВыводКратк]
    is_selected: Mapped[bool | None] = mapped_column()  # [Выбрано]
    min_s: Mapped[int | None] = mapped_column()  # [Min_S]

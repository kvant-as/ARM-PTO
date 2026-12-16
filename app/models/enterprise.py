from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Enterprise(db.Model):
    __tablename__ = "enterprises"  # SQL Server: [dbo].[tabЦПТЭР_СписокПредпр]

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # [Код]
    name: Mapped[str] = mapped_column(String(250), nullable=False)  # [Название]
    is_selected: Mapped[bool] = mapped_column(nullable=False)  # [Выбрано]
    # SQL Server: [КодТерритории]
    territory_id: Mapped[int] = mapped_column(
        ForeignKey("territories.id", name="fk_enterprises_territory_id")
    )
    # SQL Server: [КодВедомства]
    agency_id: Mapped[int] = mapped_column(ForeignKey("agencies.id", name="fk_enterprises_agency_id"))
    bank_details: Mapped[str | None] = mapped_column(String(100))  # [БанкРеквиз]
    postal_code: Mapped[int | None] = mapped_column()  # [Индекс]
    locality: Mapped[str | None] = mapped_column(String(50))  # [НаселПункт]
    address: Mapped[str | None] = mapped_column(String(100))  # [Адрес]
    contact_person: Mapped[str | None] = mapped_column(String(50))  # [Исполнитель]
    phone_numbers: Mapped[str | None] = mapped_column(String(50))  # [Телефоны]
    notes: Mapped[str | None] = mapped_column(String(500))  # [Примечание]

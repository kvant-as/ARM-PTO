from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db


class Territory(db.Model):
    __tablename__ = "territories"  # SQL Server: [dbo].[tabЦПТЭР_СправТерриторий]

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # [КодТерритории]
    city_code: Mapped[int] = mapped_column()  # [GOR]
    district_code: Mapped[int] = mapped_column()  # [RAI]
    secondary_city_code: Mapped[int] = mapped_column()  # [GOR1]
    secondary_district_code: Mapped[int] = mapped_column()  # [RAI1]
    name: Mapped[str] = mapped_column(String(100))  # [Название]
    number: Mapped[int] = mapped_column()  # [Номер]
    is_regionally_subordinate: Mapped[bool] = mapped_column()  # [ОблПодч]
    tracks_thermal_energy: Mapped[bool] = mapped_column()  # [УчетТЭ]

"""Import selected SQL Server exports into empty PostgreSQL tables."""

import argparse
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import sqlalchemy as sa

from app import create_app, db


# The DTS files have no header. Do not rely on the order of PostgreSQL columns.
INITIAL = ("boiler_types", "pump_types", "enterprises")
MODEL_FIELDS = ("id", "brand", "power")
SOURCES = {
    "boiler_performance_tests": ("tabРНИ", (
        "id", "boiler_unit_id", "organization_id", "conducted_at",
        "test_fuel_consumption", "actual_fuel_consumption", "document_id",
    )),
    "boiler_fuels": ("tabИспВидыТоплива", (
        "id", "boiler_unit_id", "fuel_type_id", "is_primary",
    )),
    "boiler_units": ("tabКотлоагрегаты", (
        "id", "boiler_house_id", "boiler_type_id", "boiler_model_id",
        "inventory_number", "registration_number", "thermal_power_unit_id",
        "rated_thermal_power", "burner_id", "primary_thermal_efficiency",
        "backup_thermal_efficiency", "electrical_power_unit_id", "rated_electrical_power",
        "primary_electrical_efficiency", "backup_electrical_efficiency", "commissioning_year",
    )),
    "meters": ("tabПриборыУчета", (
        "id", "boiler_house_id", "meter_model_id", "verified_at", "quantity",
    )),
    "pumps": ("tabНасосы", (
        "id", "boiler_house_id", "pump_model_id", "pump_type_id", "installed_power",
        "pump_count", "has_drive", "drive_count",
    )),
    "boiler_houses": ("tabМодКотельные", (
        "id", "enterprise_id", "name", "address", "registration_number", "heat_output",
        "water_heater_model_id", "economizer_model_id", "deaerator_model_id",
        "fuel_oil_heater_model_id", "meters_heat_for_heating", "meters_heat_for_hot_water",
        "combustion_controller_model_id", "installation_location_id",
        "water_treatment_system_model_id", "notes", "is_mini_chp", "electricity_output",
        "connected_heat_load",
    )),
    "boiler_types": ("tabСправТипыКотлов", ("id", "name")),
    "pump_types": ("tabСправТипыНасосов", ("id", "name")),
    "meter_types": ("tabСправВидыПриборовУчета", ("id", "name")),
    "meter_models": ("tabСправПриборыУчета", ("id", "brand", "meter_type_id")),
    "energy_types": ("tabСправВидыЭнергии", ("id", "name")),
    "energy_resource_types": ("tabСправВидыТЭР", (
        "id", "name", "unit", "coal_equivalent_factor", "standard_unit",
        "standard_unit_conversion_factor", "is_boiler_furnace_fuel", "is_local",
        "energy_type_id", "sort_order",
    )),
    "installation_locations": ("tabСправМестУст", ("id", "name")),
    "installation_types": ("tabСправТиповПрокладки", ("id", "name")),
    "insulation_types": ("tabСправТиповИзоляции", ("id", "name")),
    "organizations": ("tabСправОрганизаций", ("id", "name")),
    "reagents": ("tabСправРеагентов", ("id", "name")),
    "pump_models": ("tabСправНасосы", MODEL_FIELDS),
    "boiler_models": ("tabСправКотлоагрегаты", MODEL_FIELDS),
    "burner_models": ("tabСправГорелки", MODEL_FIELDS),
    "measurement_units": ("tabСправЕдИзм", ("id", "name", "year")),
    "combustion_controller_models": ("tabСправРегГор", MODEL_FIELDS),
    "deaerator_models": ("tabСправДеараторы", MODEL_FIELDS),
    "economizer_models": ("tabСправЭкономайзеры", MODEL_FIELDS),
    "fuel_oil_heater_models": ("tabСправМазутПодогр", MODEL_FIELDS),
    "water_heater_models": ("tabСправВодонагр", MODEL_FIELDS),
    "water_treatment_system_models": ("tabСправСистВодоподг", MODEL_FIELDS),
    "enterprises": ("tabЦПТЭР_СписокПредпр", (
        "id", "name", "is_selected", "territory_id", "agency_id", "bank_details",
        "postal_code", "locality", "address", "contact_person", "phone_numbers", "notes",
    )),
    "agencies": ("tabЦПТЭР_СправВедомств", (
        "id", "number", "name", "short_name", "use_short_name", "is_selected", "min_s",
    )),
    "territories": ("tabЦПТЭР_СправТерриторий", (
        "id", "city_code", "district_code", "secondary_city_code", "secondary_district_code",
        "name", "number", "is_regionally_subordinate", "tracks_thermal_energy",
    )),
}


def read_export(folder, table):
    filename, fields = SOURCES[table.name]
    rows = {}
    with (folder / filename).open(encoding="cp1251", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        for line, values in enumerate(reader, 1):
            if len(values) != len(fields):
                raise ValueError(f"{filename}, запись {line}: получено {len(values)} полей вместо {len(fields)}")
            row = {}
            for key, value in zip(fields, values):
                column = table.c[key]
                try:
                    if value == "" and column.nullable and not isinstance(column.type, sa.String):
                        value = None
                    elif isinstance(column.type, sa.Integer):
                        value = int(value)
                    elif isinstance(column.type, sa.Boolean):
                        value = {"True": True, "False": False}[value]
                    elif isinstance(column.type, sa.DateTime):
                        value = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
                    elif isinstance(column.type, sa.Numeric):
                        value = Decimal(value.replace(",", "."))
                        scale = column.type.scale
                        if (not value.is_finite() or value.adjusted() >= column.type.precision - scale
                                or value != round(value, scale)):
                            raise ValueError
                    elif "\x00" in value or (column.type.length is not None and len(value) > column.type.length):
                        raise ValueError
                except (KeyError, ValueError, InvalidOperation):
                    raise ValueError(f"{filename}, запись {line}: неверное поле {key}") from None
                row[key] = value
            if row["id"] in rows:
                raise ValueError(f"{filename}: повтор ID {row['id']}")
            rows[row["id"]] = row
    if not rows:
        raise ValueError(f"{filename}: нет записей")
    return rows


def verify(conn, table, expected):
    actual = {row["id"]: dict(row) for row in conn.execute(sa.select(table)).mappings()}
    if actual != expected:
        raise ValueError(f"{table.name}: содержимое таблицы отличается от выгрузки")


def transfer(conn, exports):
    conn.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
    names = ", ".join(conn.dialect.identifier_preparer.format_table(t) for t in exports)
    conn.exec_driver_sql(f"LOCK TABLE {names} IN SHARE ROW EXCLUSIVE MODE")
    for table in exports:
        if conn.scalar(sa.select(sa.exists().select_from(table))):
            raise ValueError(f"{table.name}: таблица уже содержит данные, импорт отменён")

    for table, rows in exports.items():
        conn.execute(table.insert(), list(rows.values()))
        if table.c.id.identity is not None:
            # RESTART is transactional, unlike setval. Never rewind a used counter.
            sequence = conn.scalar(sa.text("SELECT pg_get_serial_sequence(:name, 'id')"),
                                   {"name": table.name})
            if not sequence:
                raise ValueError(f"{table.name}: не найден счётчик ID")
            last, called = conn.exec_driver_sql(f"SELECT last_value, is_called FROM {sequence}").one()
            next_id = max(last + int(called), max(rows) + 1)
            conn.exec_driver_sql(f"ALTER SEQUENCE {sequence} RESTART WITH {next_id}")
        verify(conn, table, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--tables", nargs="+", choices=sorted(SOURCES), default=INITIAL,
                        help="Таблицы для текущей партии (по умолчанию первые три)")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--execute", action="store_true", help="Зафиксировать импорт")
    modes.add_argument("--verify", action="store_true", help="Только сверить данные")
    args = parser.parse_args()
    with create_app().app_context():
        tables = [t for t in db.metadata.sorted_tables if t.name in args.tables]
        exports = {table: read_export(args.folder, table) for table in tables}
        for table, rows in exports.items():
            label = "brand" if "brand" in table.c else "name"
            summary = f"{table.name}: {len(rows)}"
            if label in table.c:
                blank = sum(not r[label].strip() for r in rows.values())
                summary += f", без названия: {blank}"
            print(summary)
        with db.engine.connect() as conn:
            print(conn.scalar(sa.text("SELECT current_database()")))
            if not args.verify:
                transfer(conn, exports)
                if not args.execute:
                    conn.rollback()
                    print("Пробная загрузка проверена и отменена.")
                    return
                conn.commit()
                print("Импорт зафиксирован.")
            for table, rows in exports.items():
                verify(conn, table, rows)
            print("Все поля и ID совпадают с выгрузками.")


if __name__ == "__main__":
    main()

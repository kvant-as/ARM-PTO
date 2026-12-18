"""Keys subject to strict uniqueness in PostgreSQL and in the record editor."""
import sqlalchemy as sa


CATALOG_KEYS = {
    "organizations": ("name",),
    "documents": ("content",),
    "boiler_fuels": ("boiler_unit_id", "fuel_type_id", "is_primary"),
    "agencies": ("number",),
    "territories": ("city_code", "district_code", "secondary_city_code", "secondary_district_code"),
    "measurement_units": ("name", "year"),
    "meter_models": ("brand", "meter_type_id"),
    **dict.fromkeys((
        "boiler_types", "energy_types", "installation_locations", "installation_types",
        "insulation_types", "meter_types", "pump_types", "reagents",
    ), ("name",)),
    **dict.fromkeys((
        "boiler_models", "burner_models", "combustion_controller_models", "deaerator_models",
        "economizer_models", "fuel_oil_heater_models", "pump_models", "water_heater_models",
        "water_treatment_system_models",
    ), ("brand", "power")),
}

# Trigger checks allow existing duplicate IDs to remain referenced.
LEGACY_CATALOGS = {"boiler_models", "measurement_units", "meter_models", "pump_models"}


def postgres_key(column):
    if isinstance(column.type, sa.LargeBinary):
        return sa.func.sha256(column)
    if isinstance(column.type, sa.String):
        value = sa.func.lower(sa.func.btrim(sa.func.regexp_replace(column, "[[:space:]]+", " ", "g")))
        return sa.func.coalesce(value, "") if column.nullable else value
    return column


def register_unique_indexes(metadata):
    for name, keys in CATALOG_KEYS.items():
        if name in LEGACY_CATALOGS:
            continue
        columns = metadata.tables[name].c
        expressions = [postgres_key(columns[key]) for key in keys]
        sa.Index(f"uq_{name}_normalized", *expressions, unique=True).ddl_if(dialect="postgresql")

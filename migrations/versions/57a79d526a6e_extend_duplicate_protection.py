"""Extend duplicate protection to the remaining catalogs, fuels and documents."""
from alembic import op
import sqlalchemy as sa

revision = "57a79d526a6e"
down_revision = "32ca101a5fe4"
branch_labels = None
depends_on = None


def normalized(column):
    return f"lower(btrim(regexp_replace({column}, '[[:space:]]+', ' ', 'g')))"


INDEXES = {
    **dict.fromkeys((
        "organizations", "installation_locations", "installation_types", "insulation_types",
        "meter_types", "pump_types", "reagents",
    ), (sa.text(normalized("name")),)),
    **dict.fromkeys((
        "combustion_controller_models", "deaerator_models", "economizer_models",
        "fuel_oil_heater_models", "water_heater_models", "water_treatment_system_models",
    ), (sa.text(normalized("brand")), "power")),
    "energy_types": (sa.text(f"coalesce({normalized('name')}, '')"),),
    "documents": (sa.text("sha256(content)"),),
    "boiler_fuels": ("boiler_unit_id", "fuel_type_id", "is_primary"),
    "agencies": ("number",),
    "territories": ("city_code", "district_code", "secondary_city_code", "secondary_district_code"),
}
LEGACY_MODELS = {"pump_models": "power", "meter_models": "meter_type_id"}


def upgrade():
    for table, columns in INDEXES.items():
        op.create_index(f"uq_{table}_normalized", table, list(columns), unique=True)

    # Keep every existing model ID. Check inserts and actual key changes only.
    for table, extra in LEGACY_MODELS.items():
        op.execute(f"""
            CREATE FUNCTION guard_{table}_duplicates() RETURNS trigger
            LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
            BEGIN
                IF TG_OP = 'UPDATE' AND {normalized('OLD.brand')} = {normalized('NEW.brand')}
                        AND OLD.{extra} = NEW.{extra} THEN
                    RETURN NEW;
                END IF;
                PERFORM pg_advisory_xact_lock(TG_RELID::bigint);
                IF EXISTS (
                    SELECT 1 FROM {table} AS existing
                    WHERE {normalized('existing.brand')} = {normalized('NEW.brand')}
                      AND existing.{extra} = NEW.{extra}
                      AND (TG_OP = 'INSERT' OR existing.id <> NEW.id)
                ) THEN
                    RAISE unique_violation USING MESSAGE = 'Duplicate catalog entry in {table}';
                END IF;
                RETURN NEW;
            END
            $$;
        """)
        op.execute(f"""
            CREATE TRIGGER guard_{table}_duplicates BEFORE INSERT OR UPDATE OF brand, {extra}
            ON {table} FOR EACH ROW EXECUTE FUNCTION guard_{table}_duplicates()
        """)


def downgrade():
    for table in LEGACY_MODELS:
        op.execute(f"DROP TRIGGER guard_{table}_duplicates ON {table}")
        op.execute(f"DROP FUNCTION guard_{table}_duplicates()")
    for table in INDEXES:
        op.drop_index(f"uq_{table}_normalized", table_name=table)

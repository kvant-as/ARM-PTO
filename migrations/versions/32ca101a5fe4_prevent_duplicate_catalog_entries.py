"""Prevent new duplicates without rewriting legacy catalog records."""
from alembic import op
import sqlalchemy as sa

revision = "32ca101a5fe4"
down_revision = "9006d6816865"
branch_labels = None
depends_on = None


def normalized(column):
    return f"lower(btrim(regexp_replace({column}, '[[:space:]]+', ' ', 'g')))"


def guard_legacy_catalog(table, label, extra):
    # Existing duplicate keys are referenced by different equipment. Keep both
    # IDs usable until the records have been reviewed and merged separately.
    op.execute(f"""
        CREATE FUNCTION guard_{table}_duplicates() RETURNS trigger
        LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
        BEGIN
            IF TG_OP = 'UPDATE' AND {normalized('OLD.' + label)} = {normalized('NEW.' + label)}
                    AND OLD.{extra} IS NOT DISTINCT FROM NEW.{extra} THEN
                RETURN NEW;
            END IF;
            PERFORM pg_advisory_xact_lock(TG_RELID::bigint);
            IF EXISTS (
                SELECT 1 FROM {table} AS existing
                WHERE {normalized('existing.' + label)} = {normalized('NEW.' + label)}
                  AND existing.{extra} IS NOT DISTINCT FROM NEW.{extra}
                  AND (TG_OP = 'INSERT' OR existing.id <> NEW.id)
            ) THEN
                RAISE unique_violation USING MESSAGE = 'Duplicate catalog entry in {table}';
            END IF;
            RETURN NEW;
        END
        $$;
    """)
    op.execute(f"""
        CREATE TRIGGER guard_{table}_duplicates BEFORE INSERT OR UPDATE OF {label}, {extra}
        ON {table} FOR EACH ROW EXECUTE FUNCTION guard_{table}_duplicates()
    """)


def upgrade():
    op.create_index("uq_boiler_types_normalized", "boiler_types", [sa.text(normalized("name"))], unique=True)
    op.create_index("uq_burner_models_normalized", "burner_models",
                    [sa.text(normalized("brand")), "power"], unique=True)
    guard_legacy_catalog("boiler_models", "brand", "power")
    guard_legacy_catalog("measurement_units", "name", "year")


def downgrade():
    for table in ("measurement_units", "boiler_models"):
        op.execute(f"DROP TRIGGER guard_{table}_duplicates ON {table}")
        op.execute(f"DROP FUNCTION guard_{table}_duplicates()")
    op.drop_index("uq_burner_models_normalized", table_name="burner_models")
    op.drop_index("uq_boiler_types_normalized", table_name="boiler_types")

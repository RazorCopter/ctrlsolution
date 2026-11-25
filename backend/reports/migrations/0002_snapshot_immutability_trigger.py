"""Trigger PostgreSQL: `reports_reportsnapshot` è append-only (nessun UPDATE né DELETE, nemmeno da SQL grezzo).

Errore SQLSTATE 23000 (integrity_constraint_violation) -> `django.db.IntegrityError`. Non copre TRUNCATE né
chi ha i privilegi per eliminare il trigger (proprietario del DB): protegge da errori applicativi e da SQL
accidentale, non da un amministratore del database.
"""

from django.db import migrations

CREATE = """
CREATE FUNCTION reports_reportsnapshot_immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'reports_reportsnapshot e'' immutabile: % non consentito', TG_OP
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$;

CREATE TRIGGER reports_reportsnapshot_immutable
BEFORE UPDATE OR DELETE ON reports_reportsnapshot
FOR EACH ROW EXECUTE FUNCTION reports_reportsnapshot_immutable();
"""

DROP = """
DROP TRIGGER IF EXISTS reports_reportsnapshot_immutable ON reports_reportsnapshot;
DROP FUNCTION IF EXISTS reports_reportsnapshot_immutable();
"""


class Migration(migrations.Migration):
    dependencies = [("reports", "0001_initial")]

    operations = [migrations.RunSQL(CREATE, reverse_sql=DROP)]

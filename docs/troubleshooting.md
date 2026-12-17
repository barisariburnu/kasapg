# Troubleshooting KasaPG

## PostgreSQL restore dependencies

An archive may contain PostGIS even if the selected table has no spatial data. KasaPG prepares the selection on an isolated server. If PostGIS is missing at the destination, it rehearses the package without the extension. A successful retry with PostGIS identifies a real dependency. The destination remains unchanged during rehearsal.

If the selection requires PostGIS, choose a database with a compatible extension or ask the database administrator to provision it in the intended database. Extension availability on the server and activation in each database are separate. A database administrator can check the destination using read-only SQL.

```sql
SELECT current_database(), name, default_version, installed_version
FROM pg_available_extensions
WHERE name = 'postgis';
```

An empty result means the server does not advertise the extension. A null installed version means it is available but inactive in this database. See the [PostGIS installation guide](https://postgis.net/docs/postgis_installation.html). KasaPG does not install extensions on targets.

## Single-table copies

The table path selects catalog IDs for the table and associated definitions. It avoids unrelated views and tables. Owned sequences, primary keys and supported indexes are included. Custom types, functions, shared sequences or cross-schema references may still prevent recovery. The [PostgreSQL restore documentation](https://www.postgresql.org/docs/16/app-pgrestore.html) describes the limitations of object selection.

When **Bağımsız tablo kopyası** appears, the selected table has triggers or foreign keys. Opt in only if you want a separate recovery copy without those objects. Check the omission counts before approving. For complete application behavior, stop and plan a dependency-aware recovery with a database administrator. Structure-only mode still requires compatible column types.

A schema may reference tables outside the selection. Provide the parent tables, matching unique keys with built-in types and REFERENCES privileges. Rehearsal checks structure only for external keys. The target transaction validates the actual row relationships. For an independent copy, explicitly opt out of external keys while retaining internal relationships.

A single-table restore follows function dependencies recorded in the archive. A schema restore includes the schema's functions. Both retain CHECK constraints and can bring in referenced functions from other schemas. Review the role, planned signatures and new schemas before approving the transfer. Matching signatures and equal PostgreSQL `pg_get_functiondef` output allow reuse without changing the owner, grants or comments. Different definitions or unexpected overloads stop the plan. No automatic replacement occurs. Only SQL and PL/pgSQL invoker functions are supported. PostgreSQL [does not track every dependency in string bodies](https://www.postgresql.org/docs/16/ddl-depend.html). Preserve original names for hard-coded references and test runtime behavior separately, especially after a structure-only rehearsal.

If a rehearsal fails, record the phase and version. Never post the archive, real object names, raw SQL or database logs. Reproduce the problem with synthetic tables. If the target already contains the object, choose a new name.

## Setup and connections

- **Port in use** — Identify the existing service. Avoid stopping it. Use a separate, operator-approved loopback port with a Compose override outside the checkout.
- **Staging unavailable** — Check the stage health status, shared socket volume, peer authentication, disk space and the PostGIS package in the image. The stage service intentionally has no external network.
- **No local archives** — Check the read-only source mount, permissions, relative directory, stability delay and profile state. Encrypted archives need a matching key for their contents.
- **TLS unavailable** — The connection test never downgrades automatically. Use a TLS-capable endpoint with a trusted CA and matching hostname. Reserve unencrypted connections for isolated tests.
- **Setup already complete** — Reuse the operator’s login. Preserve the key and profile volumes. The local enrollment endpoint cannot reset an existing password.

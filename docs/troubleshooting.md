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

## Table copies

A schema selection copies its tables using the same process as a single table. Only the selected TABLE definitions are parsed. KasaPG builds plain columns, loads matching TABLE DATA entries and rehearses a fresh package. It never imports indexes, constraints, defaults, sequences, functions, policies or views.

An empty table can have a valid data entry with zero rows. If an entry is missing, KasaPG stops. PostgreSQL 16 omits generated column values from the dump, so KasaPG stops for those columns as well. Use a trusted archive with the computed values materialized as ordinary columns if needed. Identity and serial values already present in the data are copied without their generators. User-defined types unavailable in staging, partitioning and inheritance can prevent a copy.

If a rehearsal fails, record the phase and version. Never post the archive, real object names, raw SQL or database logs. Reproduce the problem with synthetic tables. If the target already contains the object, choose a new name.

## Setup and connections

- **Port in use** — Identify the existing service. Avoid stopping it. Use a separate, operator-approved loopback port with a Compose override outside the checkout.
- **Staging unavailable** — Check the stage health status, shared socket volume, peer authentication, disk space and the PostGIS package in the image. The stage service intentionally has no external network.
- **No local archives** — Check the read-only source mount, permissions, relative directory, stability delay and profile state. Encrypted archives need a matching key for their contents.
- **TLS unavailable** — The connection test never downgrades automatically. Use a TLS-capable endpoint with a trusted CA and matching hostname. Reserve unencrypted connections for isolated tests.
- **Setup already complete** — Reuse the operator’s login. Preserve the key and profile volumes. The local enrollment endpoint cannot reset an existing password.

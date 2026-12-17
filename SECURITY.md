# Security policy

## Report privately

Use **Security → Report a vulnerability** in the repository if private reporting is enabled. Otherwise request a private contact channel from the maintainers without disclosing the issue publicly. Include the affected revision, impact, expected behavior and a minimal synthetic reproduction. Never send dumps, credentials, production names, raw SQL, connection strings or identifying screenshots.

The current main branch is the maintenance target for this pilot. There is no guaranteed response time.

## Operating boundaries

- Use trusted PostgreSQL 16 custom archives only. Database restores can execute supplied code. Isolate staging from external networks and monitor scratch space. Inspect abandoned work after an interruption.
- Keep the UI on loopback. Use an authenticated SSH tunnel or an access-controlled HTTPS gateway. Block remote first enrollment and suppress logs containing plan tokens.
- Mount only the required backup and secret directories read-only. Protect the profile store and its encryption key separately. Keep keys out of the repository, terminal history and agent conversations.
- Prefer a dedicated destination role with only the privileges needed to create new objects. Verify server certificates. Never downgrade TLS automatically. Review the role shown on the single-use transfer plan. Privileges are checked again before writing.
- Review the destination, new schemas, function signatures and omissions before each transfer. Approving the plan authorizes running code from the archive with the destination role’s privileges. Reused function definitions are checked again inside the transaction. A standalone copy may lack triggers and foreign keys. A successful rehearsal does not prove every runtime dependency works.
- Stop on a target collision. After a connection interruption, verify the destination state before retrying.

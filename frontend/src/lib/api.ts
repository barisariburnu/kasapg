export type Kind = "storage" | "source" | "target";
export type Profile = {
  kind: Kind;
  name: string;
  id: string;
  enabled: boolean;
  storage?: string;
  label?: string;
  target?: string;
  mode?: "local" | "sftp";
  directory?: string;
  recursive?: boolean;
  scan_seconds?: number;
  stable_seconds?: number;
  decryption_key?: string;
  ssh_key?: string;
  fingerprint?: string;
  has_upload?: boolean;
  host?: string;
  user?: string;
  port?: number;
  database?: string;
  schema?: string;
  sslmode?: string;
  ca?: string;
};
export type Backup = {
  id: string;
  file: string;
  source_name: string;
  storage_name: string;
  storage: string;
  label: string;
  group: string;
  preferred: string;
  size: number;
  modified: number;
  encrypted: boolean;
  mode: "local" | "sftp";
  reason: string;
  stamp?: string;
  paired: boolean;
  backup_id?: string;
};
export type State = {
  items: Backup[];
  profiles: Profile[];
  targets: Pick<Profile, "id" | "name" | "database" | "schema">[];
  files: Record<"ssh" | "databasus" | "ca", string[]>;
  active: string | null;
  error: string;
};
type TableLinks = { foreign_keys: number; triggers: number };
export type Relation = {
  id: string;
  name: string;
  data_id?: string;
  links?: TableLinks | null;
};
export type Schema = { id: string; name: string; external_foreign_keys: number; tables: Relation[] };
export type Selection = { item: Backup; schema: Schema; table?: Relation };
export type Catalog = {
  database: string;
  version: string;
  dump_version: string;
  compression: string;
  created: string;
  extensions: string[];
  schemas: Schema[];
  count: number;
  data_count: number;
  unmatched: number;
  ambiguous: number;
};
export type Plan = {
  omitted?: TableLinks | null;
  functions: string[];
  reused_functions: string[];
  references: string[];
  new_schemas: string[];
  superuser: boolean;
  user: string;
  token: string;
  host: string;
  database: string;
  schema: string;
  table?: string;
  expires: number;
  rows: Record<string, number>;
};
export type HistoryEntry = { label: string; start: number; end: number; status: string };
export type Session = { active: boolean; setup: boolean };

export async function api<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(
    "./" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-KasaPG": "1" },
          body: JSON.stringify(body),
        },
  );
  if (!res.ok) {
    if (res.status === 401 && path !== "login") window.dispatchEvent(new Event("expired"));
    const data = await res.json().catch(() => null);
    throw Error(
      typeof data?.detail === "string"
        ? data.detail
        : res.status === 429
          ? "Çok fazla deneme yapıldı. Biraz bekleyin."
          : "İstek tamamlanamadı. Bağlantıyı kontrol edin.",
    );
  }
  return res.json();
}
export async function waitJob<T>(id: string): Promise<T> {
  for (;;) {
    const job = await api<{ status: string; error: string; result: T }>("api/jobs/" + id);
    if (job.status === "ok") return job.result;
    if (job.status === "error") throw Error(job.error);
    await new Promise((resolve) => setTimeout(resolve, 750));
  }
}
export async function runJob<T>(path: string, body: object = {}) {
  const { job } = await api<{ job: string }>(path, body);
  return waitJob<T>(job);
}
export const message = (e: unknown) => (e instanceof Error ? e.message : "İşlem başarısız.");
export const matches = (value: string, term: string) =>
  value.toLocaleLowerCase("tr").includes(term.trim().toLocaleLowerCase("tr"));
export const date = (t: number) =>
  new Date(t * 1000).toLocaleString("tr-TR", { dateStyle: "medium", timeStyle: "short" });
export function bytes(n: number) {
  const k = Math.min(4, Math.floor(Math.log10(Math.max(n, 1)) / 3));
  return (
    (n / 1000 ** k).toLocaleString("tr-TR", { maximumFractionDigits: 2 }) +
    " " +
    ["B", "KB", "MB", "GB", "TB"][k]
  );
}
export const num = (n: number) => n.toLocaleString("tr-TR");

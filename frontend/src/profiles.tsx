import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  Database,
  FolderOpen,
  HardDrive,
  Pencil,
  Plus,
  Server,
  Trash2,
  Unplug,
} from "lucide-react";
import { api, message, waitJob, type Kind, type Profile, type State } from "@/lib/api";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { DialogFooter } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { SuperuserConsent, FieldGroup, Empty, Notice, Modal, Select, Spinner } from "@/components/common";

type Draft = Partial<Profile> & { kind: Kind };
export type Shared = { data: State; refresh: () => Promise<void> };
type Result = {
  id: string;
  job?: string;
  schemas?: string[];
  count?: number;
  superuser?: boolean;
  tls_supported?: boolean;
  confirmation_required?: boolean;
};
const labels = { storage: "Yedek kaynağı", source: "Veritabanı eşlemesi", target: "Hedef veritabanı" };

export function Profiles({
  data,
  refresh,
  kind,
  create = false,
}: Shared & { kind: "storage" | "target"; create?: boolean }) {
  const [draft, edit] = useState<Draft | undefined>(create ? { kind } : undefined);
  const [remove, confirm] = useState<Profile>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const storage = kind === "storage";
  const list = data.profiles.filter((p) => p.kind === kind);
  const targetName = (id?: string) => data.profiles.find((p) => p.id === id)?.name || "Aktarım sırasında seç";
  const actions = (r: Profile) => (
    <div className="flex gap-1">
      <Button
        variant="ghost"
        size="icon"
        aria-label={r.name + " düzenle"}
        title="Düzenle"
        onClick={() => edit(r)}
      >
        <Pencil />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        aria-label={r.name + " sil"}
        title="Sil"
        onClick={() => {
          setError("");
          confirm(r);
        }}
      >
        <Trash2 />
      </Button>
    </div>
  );
  async function drop() {
    if (!remove) return;
    setBusy(true);
    try {
      const result = await api<Result>("api/profiles/" + remove.id + "/delete", {});
      if (result.job) await waitJob(result.job);
      await refresh();
      confirm(undefined);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  const add = (
    <Button onClick={() => edit({ kind })}>
      <Plus data-icon="inline-start" />
      {labels[kind]} ekle
    </Button>
  );
  return (
    <>
      <div className="page-title">
        <h1>{storage ? "Yedek kaynakları" : "Hedef veritabanları"}</h1>
        {add}
      </div>
      <p className="text-muted-foreground">
        {storage
          ? "Yerel klasörleri ve SFTP bağlantılarını yönetin. Varsayılan hedefi her veritabanı için ayrı seçebilirsiniz."
          : "Geri yüklemede kullanacağınız PostgreSQL bağlantılarını ve varsayılan şemaları yönetin."}
      </p>
      {!list.length && (
        <Card>
          <Empty title={"Henüz " + labels[kind].toLocaleLowerCase("tr") + " eklenmedi"}>{add}</Empty>
        </Card>
      )}
      <div className="profile-grid">
        {list.map((p) => {
          const Icon = storage ? (p.mode === "local" ? HardDrive : Server) : Database;
          const mappings = data.profiles.filter((m) => m.kind === "source" && m.storage === p.id);
          const count = data.items.filter((i) => i.storage === p.id).length;
          return (
            <Card key={p.id}>
              <CardHeader>
                <div className="flex items-center gap-3">
                  <div className="icon-tile">
                    <Icon />
                  </div>
                  <div className="min-w-0 flex-1">
                    <CardTitle className="truncate">{p.name}</CardTitle>
                    <CardDescription>
                      {storage
                        ? p.mode === "local"
                          ? "Yerel klasör"
                          : "SFTP"
                        : "PostgreSQL · " + p.database}
                    </CardDescription>
                  </div>
                  <Badge variant="outline" indicator={<i className={p.enabled ? "dot ok" : "dot"} />}>
                    {p.enabled ? "Etkin" : "Pasif"}
                  </Badge>
                  {actions(p)}
                </div>
              </CardHeader>
              <CardContent>
                <dl className="properties">
                  {storage ? (
                    <>
                      <dt>Konum</dt>
                      <dd>
                        {p.host && p.host + " · "}
                        {p.directory || "Yedek kökü"}
                      </dd>
                      <dt>Tarama aralığı</dt>
                      <dd>{p.scan_seconds ?? 300} saniye</dd>
                      <dt>Yedek sayısı</dt>
                      <dd>{count}</dd>
                    </>
                  ) : (
                    <>
                      <dt>Sunucu</dt>
                      <dd>
                        {p.host}:{p.port}
                      </dd>
                      <dt>Varsayılan şema</dt>
                      <dd>{p.schema || "Kaynak şema"}</dd>
                      <dt>TLS</dt>
                      <dd>{p.sslmode}</dd>
                    </>
                  )}
                </dl>
                {storage && (
                  <>
                    {mappings.map((m) => (
                      <div key={m.id} className="mapping">
                        <FolderOpen />
                        <div className="flex-1 min-w-0">
                          <b>
                            {m.name}
                            {!m.enabled && " · Pasif"}
                          </b>
                          <div>
                            {m.label} <ArrowRight /> {targetName(m.target)}
                          </div>
                        </div>
                        {actions(m)}
                      </div>
                    ))}
                    <Button
                      variant="outline"
                      className="mt-4"
                      onClick={() => edit({ kind: "source", storage: p.id })}
                    >
                      <Plus data-icon="inline-start" />
                      Veritabanı eşle
                    </Button>
                  </>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
      {draft && (
        <ProfileEditor
          draft={draft}
          data={data}
          close={() => edit(undefined)}
          saved={async () => {
            await refresh();
            edit(undefined);
          }}
        />
      )}
      {remove && (
        <Modal title="Kaydı sil" close={() => confirm(undefined)} busy={busy} subtitle={remove.name}>
          <div className="modal-body">
            Bu kaydı silmek istiyor musunuz? Yedek dosyaları ve veritabanları korunur.
            {error && <Notice error>{error}</Notice>}
          </div>
          <DialogFooter variant="bordered">
            <Button variant="outline" disabled={busy} onClick={() => confirm(undefined)}>
              Vazgeç
            </Button>
            <Button variant="destructive" disabled={busy} onClick={drop}>
              Sil
            </Button>
          </DialogFooter>
        </Modal>
      )}
    </>
  );
}

export function ProfileEditor({
  draft: r,
  data,
  close,
  saved,
}: {
  draft: Draft;
  data: State;
  close: () => void;
  saved: (id: string, schemas: string[], preferred: string) => Promise<void>;
}) {
  const { kind } = r;
  const storage = kind === "storage",
    target = kind === "target",
    mapping = kind === "source";
  const [mode, setMode] = useState<string>(r.mode || "local");
  const [tls, setTls] = useState(r.sslmode || "verify-full");
  const [ssh, setSsh] = useState(r.ssh_key || "");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [superuser, setSuperuser] = useState(false);
  const [confirmed, confirmRole] = useState(false);
  const [info, setInfo] = useState("");
  const [schemas, setSchemas] = useState<string[]>([]);
  const [name, setName] = useState(r.name || "");
  const [directory, setDirectory] = useState(r.directory || "");
  const groups = Array.from(
    new Set([
      ...data.items.filter((i) => i.storage === r.storage).map((i) => i.label),
      ...(r.label ? [r.label] : []),
    ]),
  );
  const current = data.profiles.find((p) => p.id === r.storage);
  const sftp = storage && mode === "sftp";
  const keyOptions = (group: keyof State["files"]) =>
    data.files[group].map((v) => <option key={v}>{v}</option>);
  function toggle(key: "enabled" | "recursive", label: string) {
    return (
      <label className="toggle-line">
        {label}
        <Switch name={key} defaultChecked={r[key] ?? true} />
      </label>
    );
  }
  async function submit(form: HTMLFormElement, test: boolean) {
    if (!form.reportValidity() || busy || (!test && superuser && !confirmed)) return;
    if (test) confirmRole(false);
    setBusy(test ? "test" : "save");
    setError("");
    setInfo("");
    try {
      const fields = new FormData(form);
      const body: Record<string, unknown> = {
        ...Object.fromEntries(fields),
        id: r.id,
        kind,
        enabled: fields.has("enabled"),
      };
      if (mapping) body.storage = r.storage;
      for (const key of ["port", "scan_seconds", "stable_seconds"])
        if (fields.has(key)) body[key] = Number(fields.get(key));
      if (storage) body.recursive = fields.has("recursive");
      const file = fields.get("upload");
      delete body.upload;
      if (sftp && !ssh && file instanceof File && file.name) {
        if (!window.isSecureContext) throw Error("SSH anahtarı için HTTPS veya yerel SSH tüneli kullanın.");
        if (!file.size || file.size > 32768)
          throw Error("Boş olmayan, en fazla 32 KB boyutunda bir dosya seçin.");
        body.ssh_upload = await file.text();
      }
      if (target && !test) body.confirm_superuser = confirmed;
      const result = await api<Result>("api/profiles" + (test ? "/test" : ""), body);
      if (test || result.confirmation_required) {
        setSchemas(result.schemas || []);
        setSuperuser(!!result.superuser);
        confirmRole(false);
        const connection =
          tls !== "disable"
            ? "TLS etkin."
            : result.tls_supported
              ? "TLS destekleniyor ancak bağlantı şifresiz."
              : "TLS desteklenmiyor. Bağlantı şifresiz.";
        setInfo(
          result.schemas
            ? "Bağlantı başarılı. " + connection + " " + result.schemas.length + " yazılabilir şema bulundu."
            : "Bağlantı başarılı. " + result.count + " yedek bulundu.",
        );
      } else {
        if (result.job) await waitJob(result.job);
        await saved(result.id, schemas, String(body.schema || ""));
      }
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }
  function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void submit(e.currentTarget, false);
  }
  return (
    <Modal
      busy={!!busy}
      close={close}
      title={labels[kind] + (r.id ? " düzenle" : " ekle")}
      subtitle={
        mapping
          ? current?.name
          : storage
            ? "Yedeklerin okunacağı klasörü tanımlayın."
            : "Mevcut bir PostgreSQL 16 veritabanına bağlanın."
      }
    >
      <form onSubmit={onSubmit}>
        <div
          className="modal-body"
          inert={!!busy}
          onChange={(event) => {
            setError("");
            const field = event.target as HTMLInputElement | HTMLSelectElement;
            if (target && ["name", "schema", "enabled"].includes(field.name)) return;
            setInfo("");
            setSuperuser(false);
            confirmRole(false);
            setSchemas([]);
          }}
        >
          {mapping && (
            <Field label="Veritabanı / yedek grubu" htmlFor="label">
              <Select
                id="label"
                name="label"
                defaultValue={r.label || ""}
                required
                onChange={(e) => {
                  if (!r.id) setName(e.target.value.slice(0, 80));
                }}
              >
                <option value="">{groups.length ? "Veritabanı seçin" : "Henüz yedek bulunamadı"}</option>
                {groups.map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </Select>
            </Field>
          )}
          <Field label={mapping ? "Görünen ad" : storage ? "Kaynak adı" : "Hedef adı"} htmlFor="name">
            <Input
              id="name"
              name="name"
              required
              maxLength={80}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </Field>
          {mapping && (
            <Field label="Varsayılan hedef" htmlFor="target">
              <Select id="target" name="target" defaultValue={r.target || ""}>
                <option value="">Aktarım sırasında seç</option>
                {data.targets.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
                {r.target && !data.targets.some((t) => t.id === r.target) && (
                  <option value={r.target}>Pasif hedef</option>
                )}
              </Select>
            </Field>
          )}
          {storage && (
            <Field label="Erişim türü" htmlFor="mode">
              <Select
                name="mode"
                id="mode"
                value={mode}
                onChange={(e) => {
                  setDirectory("");
                  setMode(e.target.value);
                }}
              >
                <option value="local">Yerel klasör</option>
                <option value="sftp">SFTP</option>
              </Select>
            </Field>
          )}
          {(sftp || target) && (
            <>
              <FieldGroup>
                <Field label="Sunucu" htmlFor="host">
                  <Input id="host" name="host" defaultValue={r.host} maxLength={253} required />
                </Field>
                <Field label="Port" htmlFor="port">
                  <Input
                    type="number"
                    id="port"
                    name="port"
                    defaultValue={r.port || (target ? 5432 : 22)}
                    min={1}
                    max={65535}
                    required
                  />
                </Field>
              </FieldGroup>
              <Field label="Kullanıcı adı" htmlFor="user">
                <Input
                  id="user"
                  name="user"
                  defaultValue={r.user}
                  maxLength={128}
                  autoComplete="off"
                  required
                />
              </Field>
            </>
          )}
          {storage && (
            <>
              <Field label="Yedek dizini" htmlFor="directory">
                <Input
                  name="directory"
                  id="directory"
                  value={directory}
                  onChange={(e) => setDirectory(e.target.value)}
                  required={sftp}
                  maxLength={512}
                  placeholder={sftp ? "Mutlak uzak dizin" : "Kök dizin için boş bırakın"}
                />
              </Field>
              {sftp && (
                <>
                  {!!data.files.ssh.length && (
                    <Field label="SSH anahtarı" htmlFor="ssh_key">
                      <Select
                        id="ssh_key"
                        name="ssh_key"
                        value={ssh}
                        onChange={(e) => setSsh(e.target.value)}
                      >
                        <option value="">Bilgisayarımdan yükle</option>
                        {keyOptions("ssh")}
                      </Select>
                    </Field>
                  )}
                  {!ssh && (
                    <Field label="SSH özel anahtar dosyası" htmlFor="upload">
                      <Input id="upload" type="file" name="upload" required={!r.has_upload} />
                      <small>
                        {r.has_upload
                          ? "Kayıtlı anahtarı korumak için boş bırakın."
                          : "Parolasız OpenSSH veya PEM özel anahtarı seçin. En fazla 32 KB."}
                      </small>
                    </Field>
                  )}
                  <Field label="SSH sunucu parmak izi" htmlFor="fingerprint">
                    <Input
                      id="fingerprint"
                      name="fingerprint"
                      placeholder={ssh ? "Boşsa known_hosts kullanılır" : "SHA256:…"}
                      required={!ssh}
                      defaultValue={r.fingerprint}
                    />
                    <small>Sunucu yöneticisinden doğruladığınız değeri girin.</small>
                  </Field>
                </>
              )}
              <details className="options">
                <summary>Tarama ve şifreleme ayarları</summary>
                <Field label="Databasus anahtarı" htmlFor="decryption_key">
                  <Select id="decryption_key" name="decryption_key" defaultValue={r.decryption_key || ""}>
                    <option value="">Anahtarsız katalog</option>
                    {keyOptions("databasus")}
                  </Select>
                </Field>
                <FieldGroup>
                  <Field label="Tarama aralığı (sn)" htmlFor="scan_seconds">
                    <Input
                      id="scan_seconds"
                      name="scan_seconds"
                      type="number"
                      required
                      min={30}
                      max={86400}
                      defaultValue={r.scan_seconds ?? 300}
                    />
                  </Field>
                  <Field label="Bekleme süresi (sn)" htmlFor="stable_seconds">
                    <Input
                      id="stable_seconds"
                      name="stable_seconds"
                      type="number"
                      required
                      min={0}
                      max={86400}
                      defaultValue={r.stable_seconds ?? 60}
                    />
                  </Field>
                </FieldGroup>
                {toggle("recursive", "Alt dizinleri tara")}
              </details>
            </>
          )}
          {target && (
            <>
              <Field label="Veritabanı" htmlFor="database">
                <Input id="database" name="database" maxLength={63} required defaultValue={r.database} />
              </Field>
              <Field label="Parola" htmlFor="password">
                <Input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="new-password"
                  maxLength={4096}
                  required={!r.id}
                  placeholder={r.id ? "Değiştirmeyecekseniz boş bırakın" : ""}
                />
              </Field>
              <Field label="TLS güvenliği" htmlFor="sslmode">
                <Select name="sslmode" id="sslmode" value={tls} onChange={(e) => setTls(e.target.value)}>
                  <option value="verify-full">Sertifika ve sunucu adını doğrula</option>
                  <option value="require">Şifreli bağlantı</option>
                  <option value="disable">Kapalı · yalnızca izole test ağı</option>
                </Select>
                <small>
                  {tls === "disable"
                    ? "Bağlantı şifrelenmez. Yalnızca izole bir ağda kullanın."
                    : "TLS desteği test ve kayıt sırasında otomatik denetlenir."}
                </small>
              </Field>
              {tls === "verify-full" && !!data.files.ca.length && (
                <Field label="Sertifika otoritesi" htmlFor="ca">
                  <Select id="ca" name="ca" defaultValue={r.ca || ""}>
                    <option value="">Sistem sertifikaları</option>
                    {keyOptions("ca")}
                  </Select>
                </Field>
              )}
              <Field label="Varsayılan hedef şema" htmlFor="schema">
                <Input
                  id="schema"
                  name="schema"
                  maxLength={63}
                  list="schemaOptions"
                  defaultValue={r.schema}
                  placeholder="Kaynak şema adını kullan"
                />
                <datalist id="schemaOptions">
                  {schemas.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </datalist>
              </Field>
            </>
          )}
          {toggle("enabled", "Etkin")}
        </div>
        {(error || info) && <Notice error={!!error}>{error || info}</Notice>}
        {superuser && <SuperuserConsent checked={confirmed} onChange={confirmRole} disabled={!!busy} />}
        <DialogFooter variant="bordered">
          {!mapping && (
            <Button
              variant="outline"
              disabled={!!busy}
              onClick={(e) => void submit(e.currentTarget.form!, true)}
            >
              {busy === "test" ? <Spinner /> : <Unplug data-icon="inline-start" />}Bağlantıyı test et
            </Button>
          )}
          <Button type="submit" disabled={!!busy || (mapping && !groups.length) || (superuser && !confirmed)}>
            {busy === "save" && <Spinner />}Kaydet
          </Button>
        </DialogFooter>
      </form>
    </Modal>
  );
}

import { useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, Plus, Play, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { Switch } from "@/components/ui/switch";
import { DialogFooter } from "@/components/ui/dialog";
import { FieldGroup, Modal, Notice, Select, Spinner } from "@/components/common";
import { date, message, num, runJob, type Selection, type Plan } from "@/lib/api";
import { ProfileEditor, type Shared } from "./profiles";

export function Restore({
  selection,
  data,
  refresh,
  close,
}: Shared & { selection: Selection; close: () => void }) {
  const { schema, table, item } = selection;
  const initial = item.preferred
    ? data.targets.find((t) => t.id === item.preferred)
    : data.targets.length === 1
      ? data.targets[0]
      : undefined;
  const [profile, choose] = useState(initial?.id || "");
  const [targetSchema, setSchema] = useState(initial?.schema || schema.name);
  const [targetTable, setTable] = useState(table?.name || "");
  const [structure, setStructure] = useState(Boolean(table && !table.data_id));
  const [standalone, setStandalone] = useState(false);
  const links = table?.links;
  const [omitExternal, setOmitExternal] = useState(false);
  const needsConsent = !!links && !standalone;
  const [adding, add] = useState(false);
  const [schemas, setSchemas] = useState<string[]>([]);
  const [plan, setPlan] = useState<Plan>();
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const source = item.source_name + " / " + schema.name + (table ? "." + table.name : " · Tüm şema");
  async function prepare(e: FormEvent) {
    e.preventDefault();
    if (busy || !profile || needsConsent) return;
    setBusy("Prova sürüyor…");
    setError("");
    try {
      setPlan(
        await runJob<Plan>("api/plans", {
          backup: item.id,
          schema_id: schema.id,
          table_id: table?.id || "",
          schema: targetSchema,
          table: targetTable,
          profile,
          structure,
          standalone,
          omit_external_keys: omitExternal,
        }),
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }
  async function approve() {
    if (!plan || busy) return;
    setBusy("Hedefe aktarılıyor…");
    setError("");
    try {
      await runJob("api/plans/" + plan.token + "/approve");
      setDone(true);
    } catch (e) {
      setError(message(e));
      setPlan(undefined);
    } finally {
      setBusy("");
    }
  }
  return (
    <>
      <Modal
        title={done ? "Geri yükleme tamamlandı" : plan ? "Aktarımı onaylayın" : "Geri yükleme planı"}
        subtitle={source}
        busy={!!busy}
        close={close}
      >
        {plan ? (
          <>
            <div className="modal-body">
              <Notice>
                {done
                  ? "Seçilen nesneler hedefte oluşturuldu."
                  : "Prova başarılı. Hedef bilgilerini kontrol edin."}
              </Notice>
              <dl className="properties">
                <dt>Sunucu</dt>
                <dd>{plan.host}</dd>
                <dt>Kullanıcı</dt>
                <dd>
                  {plan.user}
                  {plan.superuser ? " · Süper kullanıcı" : ""}
                </dd>
                <dt>Veritabanı</dt>
                <dd>{plan.database}</dd>
                <dt>Hedef</dt>
                <dd>
                  {plan.schema}.{plan.table || "*"}
                </dd>
                <dt>Kapsam</dt>
                <dd>{structure ? "Yalnızca yapı" : "Yapı ve veri"}</dd>
                {plan.omitted && (plan.omitted.triggers > 0 || plan.omitted.foreign_keys > 0) && (
                  <>
                    <dt>Kopyaya dahil değil</dt>
                    <dd>
                      {plan.omitted.triggers} tetikleyici · {plan.omitted.foreign_keys} yabancı anahtar
                    </dd>
                  </>
                )}
                {plan.new_schemas.length > 0 && (
                  <>
                    <dt>Yeni şemalar</dt>
                    <dd>{plan.new_schemas.join(", ")}</dd>
                  </>
                )}
                <dt>İçerik</dt>
                <dd>
                  {num(Object.keys(plan.rows).length)} tablo ·{" "}
                  {num(Object.values(plan.rows).reduce((n, v) => n + v, 0))} satır
                </dd>
                {!done && (
                  <>
                    <dt>Son onay zamanı</dt>
                    <dd>{date(plan.expires)}</dd>
                  </>
                )}
              </dl>
              {[
                {
                  label: done ? "Oluşturulan fonksiyonlar" : "Oluşturulacak fonksiyonlar",
                  items: plan.functions,
                },
                { label: "Hedefteki eşleşen fonksiyonlar", items: plan.reused_functions },
                { label: "Dış ilişkilerin bağlı olduğu tablolar", items: plan.references },
              ].map(
                ({ label, items }) =>
                  items.length > 0 && (
                    <details
                      key={label}
                      className="rounded-md border px-3 py-2 text-sm"
                      open={items.length <= 3}
                    >
                      <summary className="cursor-pointer font-medium">
                        {label} ({num(items.length)})
                      </summary>
                      <div className="mt-2 max-h-32 overflow-y-auto text-xs [overflow-wrap:anywhere]">
                        {items.map((item) => (
                          <div key={item}>
                            <code>{item}</code>
                          </div>
                        ))}
                      </div>
                    </details>
                  ),
              )}
              {!done && plan.references.length > 0 && (
                <p className="text-muted-foreground text-sm">
                  Dış anahtarların yapısı doğrulandı. Satırların hedefteki kayıtlarla eşleşmesi aktarım
                  sırasında denetlenecek.
                </p>
              )}
            </div>
            <DialogFooter variant="bordered">
              {done ? (
                <Button onClick={close}>
                  <CheckCircle2 />
                  Tamam
                </Button>
              ) : (
                <>
                  <Button variant="outline" disabled={!!busy} onClick={() => setPlan(undefined)}>
                    Geri dön
                  </Button>
                  <Button disabled={!!busy} onClick={approve}>
                    {busy ? <Spinner /> : <ArrowRight />}
                    {busy || "Onayla ve hedefe yükle"}
                  </Button>
                </>
              )}
            </DialogFooter>
          </>
        ) : (
          <form onSubmit={prepare}>
            <div className="modal-body">
              <Field label="Hedef profili ve veritabanı" htmlFor="profile">
                <Select
                  id="profile"
                  value={profile}
                  required
                  onChange={(e) => {
                    choose(e.target.value);
                    setSchema(data.targets.find((t) => t.id === e.target.value)?.schema || schema.name);
                    setSchemas([]);
                  }}
                >
                  <option value="">Hedef seçin</option>
                  {data.targets.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} · {t.database}
                    </option>
                  ))}
                </Select>
              </Field>
              <Button variant="outline" disabled={!!busy} onClick={() => add(true)}>
                <Plus />
                Hedef veritabanı ekle
              </Button>
              <FieldGroup>
                <Field label="Hedef şema" htmlFor="targetSchema">
                  <Input
                    required
                    id="targetSchema"
                    maxLength={63}
                    list="targetSchemas"
                    value={targetSchema}
                    onChange={(e) => setSchema(e.target.value)}
                  />
                  <datalist id="targetSchemas">
                    {schemas.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </datalist>
                </Field>
                {table && (
                  <Field label="Hedef tablo" htmlFor="targetTable">
                    <Input
                      id="targetTable"
                      maxLength={63}
                      value={targetTable}
                      onChange={(e) => setTable(e.target.value)}
                      required
                    />
                  </Field>
                )}
              </FieldGroup>
              <label className="toggle-line">
                Yalnızca yapı
                <Switch checked={structure} onCheckedChange={setStructure} />
              </label>
              {!table && schema.external_foreign_keys > 0 && (
                <div className="privilege-warning">
                  <strong>Şemalar arası ilişkiler</strong>
                  <p>
                    {num(schema.external_foreign_keys)} yabancı anahtar başka şemalardaki tablolara bağlı. Bu
                    tabloların hedefte bulunması gerekir.
                  </p>
                  <label>
                    <input
                      type="checkbox"
                      checked={omitExternal}
                      disabled={!!busy}
                      onChange={(e) => setOmitExternal(e.currentTarget.checked)}
                    />
                    Yalnızca diğer şemalara giden yabancı anahtarları kopyadan çıkar
                  </label>
                </div>
              )}
              {links && (
                <div className="privilege-warning">
                  <strong>Bağımsız tablo kopyası</strong>
                  <p>
                    Bu tabloda {links.triggers} tetikleyici ve {links.foreign_keys} yabancı anahtar var.
                    Kopyada bu işlemler ve ilişki kontrolleri çalışmaz.
                  </p>
                  <label>
                    <input
                      type="checkbox"
                      checked={standalone}
                      disabled={!!busy}
                      onChange={(e) => setStandalone(e.currentTarget.checked)}
                    />
                    Tetikleyicileri ve yabancı anahtarları kopya dışında bırakmayı onaylıyorum.
                  </label>
                </div>
              )}
              <p className="text-muted-foreground">
                Prova geçici bir veritabanında çalışır. Mevcut nesnelerin üzerine yazılmaz.
              </p>
              {error && <Notice error>{error}</Notice>}
            </div>
            <DialogFooter variant="bordered">
              <Button disabled={!!busy} variant="outline" onClick={close}>
                Vazgeç
              </Button>
              <Button type="submit" disabled={!!busy || !profile || needsConsent}>
                {busy ? <Spinner /> : error ? <RotateCcw /> : <Play />}
                {busy || "Prova başlat"}
              </Button>
            </DialogFooter>
          </form>
        )}
      </Modal>
      {adding && (
        <ProfileEditor
          draft={{ kind: "target" }}
          data={data}
          close={() => add(false)}
          saved={async (id, list, preferred) => {
            await refresh();
            choose(id);
            setSchemas(list);
            setSchema(preferred || schema.name);
            setError("");
            add(false);
          }}
        />
      )}
    </>
  );
}

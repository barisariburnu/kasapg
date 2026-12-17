import { useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, Plus, Play, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { DialogFooter } from "@/components/ui/dialog";
import { FieldGroup, Modal, Notice, Select, Spinner } from "@/components/common";
import { date, message, num, runJob, type Selection, type Plan } from "@/lib/api";
import { ProfileEditor, type Shared } from "./profiles";

function originalNames(tables: Selection["tables"]) {
  return Object.fromEntries(tables.map((t) => [t.id, t.name]));
}

const utf8 = new TextEncoder();

function nameErrors(names: Record<string, string>) {
  const counts = new Map<string, number>();
  for (const name of Object.values(names)) counts.set(name, (counts.get(name) ?? 0) + 1);
  const errors = new Map<string, string>();
  for (const [id, name] of Object.entries(names)) {
    if (!name.trim()) errors.set(id, "Hedef adı gerekli.");
    else if (utf8.encode(name).length > 63) errors.set(id, "Ad 63 baytı aşamaz.");
    else if (!/^[\p{L}_][\p{L}\p{N}_$]*$/u.test(name) || /^(pg_|information_schema$)/i.test(name))
      errors.set(id, "Geçersiz tablo adı.");
    else if (counts.get(name)! > 1) errors.set(id, "Bu ad başka bir tabloda kullanılıyor.");
  }
  return errors;
}

function TableSummary({ tables, plan }: { tables: Selection["tables"]; plan: Plan }) {
  return (
    <div className="max-h-48 shrink-0 overflow-y-auto rounded-md border text-caption">
      <table className="w-full table-fixed text-left [overflow-wrap:anywhere]">
        <thead className="sticky top-0 bg-muted">
          <tr>
            <th className="px-3 py-2 font-medium">Kaynak tablo</th>
            <th className="px-2 py-2 font-medium">Hedef tablo</th>
            <th className="w-20 px-3 py-2 text-right font-medium">Satır</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {tables.map((t) => {
            const target = plan.names[t.name];
            return (
              <tr key={t.id}>
                <td className="px-3 py-2 text-muted-foreground">{t.name}</td>
                <td className="px-2 py-2 font-medium">{target}</td>
                <td className="px-3 py-2 text-right tabular-nums">{num(plan.rows[target])}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function Restore({
  selection,
  data,
  refresh,
  close,
}: Shared & { selection: Selection; close: () => void }) {
  const { schema, tables, item } = selection;
  const table = tables.length === 1 ? tables[0] : undefined;
  const initial = item.preferred
    ? data.targets.find((t) => t.id === item.preferred)
    : data.targets.length === 1
      ? data.targets[0]
      : undefined;
  const [profile, choose] = useState(initial?.id || "");
  const [targetSchema, setSchema] = useState(initial?.schema || schema.name);
  const [names, setNames] = useState(() => originalNames(tables));
  const errors = nameErrors(names);
  function rename(id: string, value: string) {
    setNames((current) => ({ ...current, [id]: value }));
    setError("");
  }
  const missingData = !tables.length || tables.some((t) => !t.data_id);
  const [adding, add] = useState(false);
  const [schemas, setSchemas] = useState<string[]>([]);
  const [plan, setPlan] = useState<Plan>();
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const source =
    item.source_name +
    " / " +
    schema.name +
    (table ? "." + table.name : " · " + num(tables.length) + " tablo");
  async function prepare(e: FormEvent) {
    e.preventDefault();
    if (busy || !profile || missingData || errors.size) return;
    setBusy("Prova sürüyor…");
    setError("");
    try {
      setPlan(
        await runJob<Plan>("api/plans", {
          backup: item.id,
          schema_id: schema.id,
          table_ids: tables.map((t) => t.id),
          schema: targetSchema,
          ...(table ? { table: names[table.id] } : { table_names: names }),
          profile,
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
                  ? "Tablolar ve satırları hedefe kopyalandı."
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
                  {plan.schema}
                  {plan.table && "." + plan.table}
                </dd>
                <dt>Kapsam</dt>
                <dd>Yalnızca sütunlar ve satırlar</dd>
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
              {!table && <TableSummary tables={tables} plan={plan} />}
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
                  disabled={!!busy}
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
                <Field
                  className={!table ? "col-span-full" : undefined}
                  label="Hedef şema"
                  htmlFor="targetSchema"
                >
                  <Input
                    required
                    id="targetSchema"
                    disabled={!!busy}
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
                      value={names[table.id]}
                      disabled={!!busy}
                      aria-invalid={errors.has(table.id)}
                      onChange={(e) => rename(table.id, e.target.value)}
                      required
                    />
                  </Field>
                )}
              </FieldGroup>
              {table ? (
                errors.has(table.id) && <Notice error>{errors.get(table.id)}</Notice>
              ) : (
                <section className="shrink-0">
                  <div className="mb-1 flex items-center justify-between gap-2">
                    <span className="text-caption font-medium">Tablo adları ({num(tables.length)})</span>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={!!busy || tables.every((t) => names[t.id] === t.name)}
                      onClick={() => {
                        setNames(originalNames(tables));
                        setError("");
                      }}
                    >
                      <RotateCcw /> Adları sıfırla
                    </Button>
                  </div>
                  <div className="max-h-56 overflow-y-auto rounded-lg border text-caption">
                    <div className="sticky top-0 z-10 grid grid-cols-[2fr_3fr] gap-3 bg-muted px-3 py-2 font-medium">
                      <span>Kaynak tablo</span>
                      <span>Hedef tablo</span>
                    </div>
                    <div className="divide-y">
                      {tables.map((t) => (
                        <div
                          key={t.id}
                          className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-center gap-3 px-3 py-2"
                        >
                          <label className="[overflow-wrap:anywhere]" htmlFor={"table-" + t.id}>
                            {t.name}
                          </label>
                          <div className="min-w-0">
                            <Input
                              id={"table-" + t.id}
                              value={names[t.id]}
                              required
                              disabled={!!busy}
                              aria-label={t.name + " için hedef tablo adı"}
                              autoComplete="off"
                              aria-invalid={errors.has(t.id)}
                              aria-describedby={errors.has(t.id) ? "error-" + t.id : undefined}
                              className="aria-invalid:border-destructive"
                              onChange={(e) => rename(t.id, e.target.value)}
                            />
                            {errors.has(t.id) && (
                              <p id={"error-" + t.id} role="alert" className="mt-1 text-destructive">
                                {errors.get(t.id)}
                              </p>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </section>
              )}
              {missingData ? (
                <Notice error>Seçimde verisi arşivlenmemiş tablo var. Veri içeren bir yedek seçin.</Notice>
              ) : (
                <p className="text-muted-foreground">
                  Yalnızca sütun adları, veri tipleri ve yedekteki satırlar kopyalanır. Anahtarlar, kısıtlar,
                  indeksler ve otomatik değer üretimi taşınmaz. Mevcut tabloların üzerine yazılmaz.
                </p>
              )}
              {error && <Notice error>{error}</Notice>}
            </div>
            <DialogFooter variant="bordered">
              <Button disabled={!!busy} variant="outline" onClick={close}>
                Vazgeç
              </Button>
              <Button type="submit" disabled={!!busy || !profile || missingData || errors.size > 0}>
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

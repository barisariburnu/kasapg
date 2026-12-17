import { useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, Plus, Play, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { DialogFooter } from "@/components/ui/dialog";
import { FieldGroup, Modal, Notice, Select, Spinner } from "@/components/common";
import { date, message, num, runJob, type Selection, type Plan } from "@/lib/api";
import { ProfileEditor, type Shared } from "./profiles";

function TableSummary({ tables, rows }: { tables: Selection["tables"]; rows?: Plan["rows"] }) {
  return (
    <section className="shrink-0">
      <div className="mb-1.5 flex items-center justify-between text-caption font-medium">
        <span>Seçilen tablolar ({num(tables.length)})</span>
        <span className="text-muted-foreground">{rows ? "Satır sayısı" : "Adları korunur"}</span>
      </div>
      <ul className="max-h-36 divide-y overflow-y-auto rounded-md border text-caption">
        {tables.map((t) => (
          <li key={t.id} className="flex items-center justify-between gap-3 px-3 py-1.5">
            <span className="[overflow-wrap:anywhere]">{t.name}</span>
            {rows && <span className="shrink-0 tabular-nums">{num(rows[t.name])}</span>}
          </li>
        ))}
      </ul>
    </section>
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
  const [targetTable, setTable] = useState(table?.name || "");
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
    if (busy || !profile || missingData) return;
    setBusy("Prova sürüyor…");
    setError("");
    try {
      setPlan(
        await runJob<Plan>("api/plans", {
          backup: item.id,
          schema_id: schema.id,
          table_ids: tables.map((t) => t.id),
          schema: targetSchema,
          table: targetTable,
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
              {!table && <TableSummary tables={tables} rows={plan.rows} />}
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
              {!table && <TableSummary tables={tables} />}
              <FieldGroup>
                <Field
                  className={!table ? "col-span-full" : undefined}
                  label="Hedef şema"
                  htmlFor="targetSchema"
                >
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
              <Button type="submit" disabled={!!busy || !profile || missingData}>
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

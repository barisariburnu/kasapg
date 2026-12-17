import { useEffect, useMemo, useState } from "react";
import {
  Archive,
  CalendarDays,
  ChevronDown,
  ChevronRight,
  Database,
  FileKey2,
  Folder,
  FolderOpen,
  HardDrive,
  LockKeyhole,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Table2,
  TriangleAlert,
} from "lucide-react";
import {
  api,
  bytes,
  date,
  matches,
  message,
  num,
  runJob,
  type Backup,
  type Catalog,
  type Relation,
  type Schema,
  type Selection,
} from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Empty, Notice, SearchBox, Select, Spinner } from "@/components/common";
import type { Shared } from "./profiles";
import { Restore } from "./restore";

function Summary({ items }: { items: Backup[] }) {
  const total = items.reduce((sum, i) => sum + i.size, 0);
  const encrypted = items.filter((i) => i.encrypted).length;
  const groups = new Set(items.map((i) => i.storage + "/" + i.label)).size;
  const buckets = new Map<string, number[]>();
  for (const item of items) {
    const day = new Date(item.modified * 1000).toLocaleDateString("tr-TR");
    const bucket = buckets.get(day) || [0, 0];
    bucket[0]++;
    bucket[1] += item.size;
    buckets.set(day, bucket);
  }
  const days = Array.from(buckets.entries()).slice(0, 12).reverse();
  const maxCount = Math.max(1, ...days.map(([, v]) => v[0]));
  const maxSize = Math.max(1, ...days.map(([, v]) => v[1]));
  const percent = items.length ? Math.round((100 * encrypted) / items.length) : 0;
  const line = days
    .map(([, v], i) => [4 + (i * 102) / Math.max(1, days.length - 1), 40 - (34 * v[1]) / maxSize].join(","))
    .join(" ");
  const cards = [
    {
      icon: Archive,
      title: "Toplam yedek",
      value: num(items.length),
      caption: groups + " yedek grubu",
      graphic: (
        <svg viewBox="0 0 110 44">
          {days.map(([day, v], i) => (
            <rect
              key={day}
              x={106 - (days.length - i) * 8.8}
              y={41 - (37 * v[0]) / maxCount}
              width="6.6"
              height={(37 * v[0]) / maxCount}
              rx="1.8"
              className={i === days.length - 1 ? "bar-active" : "bar"}
            >
              <title>{day + " · " + v[0] + " yedek"}</title>
            </rect>
          ))}
        </svg>
      ),
    },
    {
      icon: HardDrive,
      title: "Toplam boyut",
      value: bytes(total),
      caption: "Ortalama " + bytes(total / Math.max(1, items.length)),
      graphic:
        days.length > 1 ? (
          <svg viewBox="0 0 110 44">
            <defs>
              <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
                <stop stopColor="currentColor" stopOpacity=".13" />
                <stop offset="1" stopColor="currentColor" stopOpacity="0" />
              </linearGradient>
            </defs>
            <polygon points={"4,44 " + line + " 106,44"} fill="url(#fade)" />
            <polyline
              points={line}
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
          </svg>
        ) : null,
    },
    {
      icon: ShieldCheck,
      title: "Şifreli yedekler",
      value: num(encrypted),
      caption: items.length ? "Şifreleme oranı %" + percent : "Henüz yedek yok",
      graphic: (
        <svg viewBox="0 0 110 54">
          <circle cx="81" cy="27" r="22" className="ring-track" />
          <circle
            cx="81"
            cy="27"
            r="22"
            className="ring-amount"
            pathLength="100"
            strokeDasharray={percent + " 100"}
            transform="rotate(-90 81 27)"
          />
          <text x="81" y="31" textAnchor="middle" fontSize="11" fontWeight="600" fill="currentColor">
            %{percent}
          </text>
        </svg>
      ),
    },
  ];
  return (
    <div className="summary">
      {cards.map(({ title, value, caption, graphic, icon: Icon }) => (
        <Card key={title}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Icon />
              {title}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="stat">{value}</div>
            <div className="sub">{caption}</div>
            <div className="spark" aria-hidden>
              {graphic}
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

// Deduplicate requests while a view is reopened. Only the server retains completed catalogs.
const pending = new Map<string, Promise<Catalog | null>>();
function load(item: Backup, allowRemote: boolean) {
  const path = "api/catalog/" + item.id;
  const inflight = pending.get(item.id);
  if (inflight) return inflight;
  const promise = (async () => {
    const cached = await api<Catalog | null>(path);
    if (cached || (item.mode === "sftp" && !allowRemote)) return cached;
    await runJob(path);
    const result = await api<Catalog | null>(path);
    if (!result) throw Error("Katalog yenilendi. İçeriği tekrar açın.");
    return result;
  })().finally(() => pending.delete(item.id));
  pending.set(item.id, promise);
  return promise;
}

function SchemaRow({
  schema,
  first,
  filter,
  selection,
  choose,
}: {
  schema: Schema;
  first: boolean;
  filter: string;
  selection?: Selection;
  choose: (schema: Schema, tables: Relation[]) => void;
}) {
  const [open, toggle] = useState(first);
  const tables =
    filter && !matches(schema.name, filter)
      ? schema.tables.filter((t) => matches(t.name, filter))
      : schema.tables;
  const expanded = open || !!filter;
  if (filter && !tables.length && !matches(schema.name, filter)) return null;
  const locked = !!selection && selection.schema.id !== schema.id;
  const selected = new Set(locked ? [] : selection?.tables.map((t) => t.id));
  const available = tables.filter((t) => t.data_id);
  const count = available.filter((t) => selected.has(t.id)).length;
  const all = count > 0 && count === available.length;
  const subset = tables.length !== schema.tables.length;

  function change(rows: Relation[], checked: boolean) {
    const next = new Set(selected);
    for (const row of rows) {
      if (checked) next.add(row.id);
      else next.delete(row.id);
    }
    choose(
      schema,
      schema.tables.filter((t) => next.has(t.id)),
    );
  }

  return (
    <div className="branch" title={locked ? "Başka bir şema için önce seçimi temizleyin." : undefined}>
      <div className={cn("schema-row", selected.size > 0 && "picked")}>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-expanded={expanded}
          disabled={!!filter}
          aria-label={schema.name + " şemasını aç veya kapat"}
          onClick={() => toggle(!open)}
        >
          {expanded ? <ChevronDown /> : <ChevronRight />}
        </Button>
        <label>
          <input
            type="checkbox"
            aria-label={schema.name + (subset ? " eşleşen tablolar" : " tüm tablolar")}
            checked={all}
            ref={(el) => {
              if (el) el.indeterminate = count > 0 && !all;
            }}
            disabled={locked || !available.length}
            onChange={(e) => change(available, e.currentTarget.checked)}
          />
          {expanded ? <FolderOpen /> : <Folder />}
          <b>{schema.name}</b>
          <small>
            {num(tables.length)} {subset ? "eşleşme" : "tablo"}
          </small>
        </label>
      </div>
      {expanded &&
        tables.map((t) => (
          <label className={cn("relation", selected.has(t.id) && "picked")} key={t.id}>
            <input
              type="checkbox"
              aria-label={schema.name + "." + t.name}
              checked={selected.has(t.id)}
              disabled={locked || !t.data_id}
              onChange={(e) => change([t], e.currentTarget.checked)}
            />
            <Table2 />
            <span>{t.name}</span>
            {!t.data_id && <small>Veri arşivlenmemiş</small>}
          </label>
        ))}
    </div>
  );
}

function Detail({
  item,
  onSelect,
  onBusy,
}: {
  item: Backup;
  onSelect: (s: Selection) => void;
  onBusy: (b: boolean) => void;
}) {
  const [cat, setCat] = useState<Catalog | null>(null);
  const [selection, choose] = useState<Selection>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(!item.reason);
  const [attempt, read] = useState(0);
  const [filter, search] = useState("");
  const [tab, show] = useState("objects");
  useEffect(() => {
    if (item.reason) return;
    let live = true;
    setLoading(true);
    onBusy(true);
    setError("");
    // A filter can change the selection while another local archive is still being read.
    Promise.allSettled([...pending.values()])
      .then(() => (live ? load(item, attempt > 0) : null))
      .then((result) => {
        if (live) setCat(result);
      })
      .catch((e) => {
        if (live) setError(message(e));
      })
      .finally(() => {
        if (live) {
          setLoading(false);
          onBusy(false);
        }
      });
    return () => {
      live = false;
      onBusy(false);
    };
  }, [item.id, item.modified, item.reason, attempt, onBusy]);
  const details = [
    ["Dosya", item.file],
    ["Kaynak", item.storage_name],
    ["Yedek kimliği", item.backup_id],
    ["Metadata", item.paired ? "Eşleşti" : "Yok"],
    ["Değiştirilme", date(item.modified)],
    ["Dosya adı zamanı", item.stamp?.replace("T", " ")],
    ["Arşiv tarihi", cat?.created],
    ["Biçim", cat ? "Custom · " + (cat.compression || "—") : item.encrypted ? "Databasus" : "—"],
    ["Şifreleme", item.encrypted ? "AES-256-GCM" : "Yok"],
    ["PostgreSQL", cat?.version],
    ["pg_dump", cat?.dump_version],
    ["Eklentiler", cat?.extensions.join(", ") || "—"],
    ["Veri girdisi", cat?.data_count],
    ["Tanımsız veri girdisi", cat?.unmatched],
    ["Belirsiz girdi", cat?.ambiguous],
  ] as const;
  const first = cat?.schemas.find((s) => s.tables.length)?.id;
  return (
    <Card className="detail panel">
      <CardHeader>
        <div className="flex items-center gap-3">
          <div className="icon-tile">
            <Database />
          </div>
          <div className="grow min-w-0">
            <CardTitle className="truncate" title={cat?.database || item.label}>
              {cat?.database || item.label}
            </CardTitle>
            <div className="sub truncate">
              {date(item.modified)} · {bytes(item.size)}
            </div>
          </div>
          {item.encrypted && (
            <Badge variant="outline">
              <LockKeyhole /> AES-256
            </Badge>
          )}
        </div>
        {cat && (
          <div className="summary-line">
            <span>PostgreSQL {cat.version?.split(" ")[0]}</span>
            <span>{num(cat.schemas.length)} şema</span>
            <span>{num(cat.count)} tablo</span>
          </div>
        )}
      </CardHeader>
      <Tabs value={tab} onValueChange={show} className="detail-tabs">
        <TabsList className="mx-card mb-3">
          <TabsTrigger value="objects">İçerik</TabsTrigger>
          <TabsTrigger value="file">Dosya bilgileri</TabsTrigger>
        </TabsList>
        <TabsContent value="objects" className="objects">
          {loading ? (
            <div className="grid gap-3 px-card" role="status">
              <p className="inline-flex items-center gap-2">
                <Spinner />
                {item.encrypted ? "Şifre çözülüyor, katalog okunuyor…" : "Katalog okunuyor…"}
              </p>
              {[1, 2, 3].map((x) => (
                <Skeleton key={x} className="h-8" />
              ))}
            </div>
          ) : item.reason || error || !cat ? (
            <Empty title={item.reason || error || "Uzak yedek"}>
              {!item.reason && (
                <>
                  {!error && <p>Seçilen arşiv geçici alana indirilecek.</p>}
                  <Button onClick={() => read((n) => n + 1)}>
                    <FileKey2 />
                    {error ? "Tekrar dene" : "İçeriği aç"}
                  </Button>
                </>
              )}
            </Empty>
          ) : (
            <>
              <div className="px-card pb-2">
                <SearchBox label="Şema veya tablo ara" value={filter} onChange={search} />
              </div>
              <div className="tree scroll">
                {cat.schemas.map((s) => (
                  <SchemaRow
                    key={s.id}
                    schema={s}
                    first={s.id === first}
                    filter={filter}
                    selection={selection}
                    choose={(schema, tables) => choose(tables.length ? { item, schema, tables } : undefined)}
                  />
                ))}
                <p className="no-match">Eşleşen şema veya tablo yok.</p>
              </div>
            </>
          )}
        </TabsContent>
        <TabsContent value="file" className="scroll px-card pb-4">
          <dl className="properties">
            {details.map(([key, value]) => (
              <div className="contents" key={key}>
                <dt>{key}</dt>
                <dd>{value ?? "—"}</dd>
              </div>
            ))}
          </dl>
        </TabsContent>
      </Tabs>
      {tab === "objects" && (
        <div className="restore-bar">
          <div className="flex min-w-0 items-center justify-between gap-2">
            <span className="min-w-0 text-caption" aria-live="polite">
              {selection ? (
                <>
                  <strong className="block truncate">
                    {selection.schema.name} · {num(selection.tables.length)} tablo seçildi
                  </strong>
                  <span className="text-muted-foreground">Tek şemadan seçim yapabilirsiniz.</span>
                </>
              ) : (
                "Aynı şemadan bir veya daha fazla tablo seçin."
              )}
            </span>
            {selection && (
              <Button variant="ghost" size="sm" aria-label="Seçimi temizle" onClick={() => choose(undefined)}>
                Temizle
              </Button>
            )}
          </div>
          <Button disabled={!selection || loading} onClick={() => selection && onSelect(selection)}>
            <RotateCcw />
            Geri yüklemeyi planla
          </Button>
        </div>
      )}
    </Card>
  );
}

export function Backups({
  data,
  refresh,
  source,
  addSource,
  goSources,
  busy,
  setBusy,
}: Shared & {
  source: string;
  addSource: () => void;
  goSources: () => void;
  busy: boolean;
  setBusy: (b: boolean) => void;
}) {
  const [query, search] = useState("");
  const [days, period] = useState("0");
  const [group, setGroup] = useState("");
  const [id, select] = useState("");
  const [version, bump] = useState(0);
  const [scanning, scan] = useState(false);
  const [error, setError] = useState("");
  const [restore, plan] = useState<Selection>();
  const items = useMemo(
    () =>
      data.items.filter(
        (i) =>
          (!source || source === i.storage) &&
          (!Number(days) || Date.now() / 1000 - i.modified <= Number(days) * 86400),
      ),
    [data.items, source, days],
  );
  const groups = Array.from(new Map(items.map((i) => [i.storage + "/" + i.label, i.source_name])));
  const rows = items.filter(
    (i) =>
      (!group || group === i.storage + "/" + i.label) &&
      matches([i.source_name, i.storage_name, i.file, date(i.modified)].join(" "), query),
  );
  const item = rows.find((i) => i.id === id) || rows[0];
  async function rescan() {
    scan(true);
    setBusy(true);
    setError("");
    try {
      await runJob("api/scan");
      await refresh();
      bump((n) => n + 1);
    } catch (e) {
      setError(message(e));
    } finally {
      scan(false);
      setBusy(false);
    }
  }
  const hasSources = data.profiles.some((p) => p.kind === "storage");
  return (
    <>
      <div className="page-title">
        <h1>Yedekler</h1>
        <div className="toolbar">
          <div className="date-select">
            <CalendarDays />
            <Select
              aria-label="Tarih aralığı"
              value={days}
              disabled={busy}
              onChange={(e) => {
                period(e.target.value);
                setGroup("");
              }}
            >
              <option value="0">Tüm tarihler</option>
              {[7, 30, 90].map((d) => (
                <option key={d} value={d}>
                  Son {d} gün
                </option>
              ))}
            </Select>
          </div>
          <Button onClick={rescan} disabled={busy}>
            {scanning ? <Spinner /> : <RefreshCw />}Yeniden tara
          </Button>
        </div>
      </div>
      {error && <Notice error>{error}</Notice>}
      <Summary items={rows} />
      {!hasSources ? (
        <Card>
          <Empty title="İlk yedek kaynağınızı ekleyin">
            <p>Yerel klasörünüzü veya SFTP sunucunuzu bağlayarak yedekleri listeleyin.</p>
            <Button onClick={addSource}>Yedek kaynağı ekle</Button>
          </Empty>
        </Card>
      ) : (
        <div className="workspace">
          <Card className="panel">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Yedek arşivi</CardTitle>
                <Badge variant="muted">{num(rows.length)} yedek</Badge>
              </div>
              <div className="flex flex-col gap-2 mt-2">
                {(groups.length > 1 || group) && (
                  <Select
                    value={group}
                    aria-label="Veritabanı seçin"
                    disabled={busy}
                    onChange={(e) => setGroup(e.target.value)}
                  >
                    <option value="">Tüm veritabanları</option>
                    {groups.map(([key, name]) => (
                      <option key={key} value={key}>
                        {name}
                      </option>
                    ))}
                  </Select>
                )}
                <SearchBox label="Yedek ara" value={query} onChange={search} />
              </div>
            </CardHeader>
            <div className="archive-list scroll">
              {rows.map((i) => (
                <button
                  className={cn("backup", i.id === item?.id && "picked")}
                  key={i.id}
                  disabled={busy}
                  onClick={() => select(i.id)}
                  aria-pressed={i.id === item?.id}
                  title={i.file}
                >
                  <div className="icon-tile">
                    <Database />
                  </div>
                  <div className="grow min-w-0">
                    <strong className="truncate">{i.source_name}</strong>
                    <small className="truncate">{date(i.modified)}</small>
                  </div>
                  {i.reason ? <TriangleAlert className="warning" /> : i.encrypted ? <LockKeyhole /> : null}
                  <small>{bytes(i.size)}</small>
                  <ChevronRight />
                </button>
              ))}
              {!rows.length && (
                <Empty title={items.length ? "Eşleşen yedek yok" : "Yedek bulunamadı"}>
                  {group || query || days !== "0" ? (
                    <Button
                      variant="outline"
                      onClick={() => {
                        setGroup("");
                        search("");
                        period("0");
                      }}
                    >
                      Filtreleri temizle
                    </Button>
                  ) : (
                    <Button variant="outline" onClick={goSources}>
                      Kaynakları yönet
                    </Button>
                  )}
                </Empty>
              )}
            </div>
          </Card>
          {item ? (
            <Detail
              key={[item.id, item.modified, version].join("-")}
              item={item}
              onSelect={plan}
              onBusy={setBusy}
            />
          ) : (
            <Card>
              <Empty title="İncelemek için bir yedek seçin" />
            </Card>
          )}
        </div>
      )}
      {restore && <Restore selection={restore} data={data} refresh={refresh} close={() => plan(undefined)} />}
    </>
  );
}

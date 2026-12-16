import { useCallback, useEffect, useState, type FormEvent } from "react";
import { setNonce } from "get-nonce";
import { createRoot } from "react-dom/client";
import {
  Archive,
  ArrowRight,
  ChevronsUpDown,
  Clock3,
  Database,
  DatabaseZap,
  FolderOpen,
  HardDrive,
  History,
  Layers,
  LogOut,
  Menu,
  Moon,
  PanelLeft,
  RefreshCw,
  Search,
  Server,
  Sun,
} from "lucide-react";
import { api, date, matches, message, waitJob, type HistoryEntry, type Session, type State } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { Card, CardHeader, CardContent, CardDescription, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar } from "@/components/ui/avatar";
import { Table, TableCell, TableHead, TableRow, TableRegion } from "@/components/ui/table";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Modal, SearchBox, Notice, Spinner, Empty } from "@/components/common";
import { Backups } from "./backups";
import { Profiles } from "./profiles";
import "./style.css";

const pages = [
  { id: "backups", label: "Yedekler", icon: Archive },
  { id: "history", label: "İşlem geçmişi", icon: History },
  { id: "storage", label: "Yedek kaynakları", icon: FolderOpen },
  { id: "target", label: "Hedef veritabanları", icon: DatabaseZap },
] as const;
type Page = (typeof pages)[number]["id"];
function Brand() {
  return (
    <div className="brand">
      <div>
        <Database />
      </div>
      KasaPG
    </div>
  );
}
function Theme() {
  const [dark, set] = useState(document.documentElement.classList.contains("dark"));
  const label = dark ? "Açık temaya geç" : "Koyu temaya geç";
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={label}
      title={label}
      onClick={() => {
        document.documentElement.classList.toggle("dark", !dark);
        set(!dark);
        localStorage.setItem("kasapg-theme", dark ? "light" : "dark");
      }}
    >
      {dark ? <Sun /> : <Moon />}
    </Button>
  );
}

function Login({ setup, enter }: { setup: boolean; enter: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const restricted = setup && !local;
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const values = new FormData(e.currentTarget);
    const password = values.get("password");
    if (setup && password !== values.get("repeat")) {
      setError("Parolalar eşleşmiyor.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api(setup ? "setup" : "login", { password });
      enter();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login">
      <div className="absolute right-5 top-5">
        <Theme />
      </div>
      <section className="w-full max-w-sm">
        <Brand />
        <Card>
          <CardHeader>
            <h1>{restricted ? "İlk kurulum gerekli" : setup ? "İlk kurulum" : "Oturum aç"}</h1>
            <CardDescription>
              {restricted
                ? "Önce yerel panelden veya SSH tüneli üzerinden uygulama parolasını oluşturun."
                : setup
                  ? "KasaPG için en az 16 karakterli bir parola oluşturun."
                  : "PostgreSQL yedeklerinizi yönetmek için parolanızı girin."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {restricted ? (
              <Button className="w-full" onClick={() => location.reload()}>
                Yenile
              </Button>
            ) : (
              <form onSubmit={submit} className="grid gap-4">
                <Field label="Uygulama parolası" htmlFor="password">
                  <Input
                    type="password"
                    name="password"
                    id="password"
                    placeholder="Parolanızı girin"
                    autoComplete={setup ? "new-password" : "current-password"}
                    required
                    maxLength={1024}
                    minLength={setup ? 16 : 1}
                  />
                </Field>
                {setup && (
                  <Field label="Parolayı doğrulayın" htmlFor="repeat">
                    <Input
                      type="password"
                      name="repeat"
                      id="repeat"
                      autoComplete="new-password"
                      maxLength={1024}
                      required
                    />
                  </Field>
                )}
                {error && <Notice error>{error}</Notice>}
                <Button disabled={busy} type="submit">
                  {busy ? <Spinner /> : null}
                  {setup ? "Parola oluştur ve başla" : "Giriş yap"}
                  <ArrowRight data-icon="inline-end" />
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      </section>
    </main>
  );
}

function HistoryPage() {
  const [rows, set] = useState<HistoryEntry[]>();
  const [error, fail] = useState("");
  const refresh = useCallback(async () => {
    fail("");
    try {
      set(await api<HistoryEntry[]>("api/history"));
    } catch (e) {
      fail(message(e));
    }
  }, []);
  useEffect(() => {
    void refresh();
  }, [refresh]);
  return (
    <>
      <div className="page-title">
        <h1>İşlem geçmişi</h1>
        <Button variant="outline" onClick={refresh}>
          <RefreshCw />
          Yenile
        </Button>
      </div>
      {error && <Notice error>{error}</Notice>}
      <Card>
        <CardHeader>
          <CardTitle>Son işlemler</CardTitle>
          <CardDescription>Son 100 tarama, katalog, prova ve aktarım işlemi</CardDescription>
        </CardHeader>
        {!rows ? (
          <CardContent>
            <Spinner />
          </CardContent>
        ) : !rows.length ? (
          <Empty title="Henüz işlem yok" />
        ) : (
          <TableRegion label="İşlem geçmişi" className="history">
            <Table>
              <thead>
                <TableRow>
                  {["İşlem", "Başlangıç", "Süre", "Durum"].map((h) => (
                    <TableHead key={h}>{h}</TableHead>
                  ))}
                </TableRow>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <TableRow key={r.start + "-" + i}>
                    <TableCell>
                      <span className="flex items-center gap-2">
                        <Clock3 />
                        {r.label}
                      </span>
                    </TableCell>
                    <TableCell>{date(r.start)}</TableCell>
                    <TableCell>
                      {Math.max(0, r.end - r.start).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} sn
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant="outline"
                        indicator={<i className={cn("dot", r.status === "ok" ? "ok" : "bad")} />}
                      >
                        {r.status === "ok" ? "Tamamlandı" : "Başarısız"}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </tbody>
            </Table>
          </TableRegion>
        )}
      </Card>
    </>
  );
}

function Dashboard({ exit }: { exit: () => void }) {
  const [data, setData] = useState<State>();
  const [error, fail] = useState("");
  const [page, setPage] = useState<Page>("backups");
  const [create, setCreate] = useState(false);
  const [source, setSource] = useState("");
  const [busy, setBusy] = useState(false);
  const [folded, fold] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [command, open] = useState(false);
  const [filter, search] = useState("");
  const refresh = useCallback(async () => {
    fail("");
    let snapshot = await api<State>("api");
    if (snapshot.active) {
      try {
        await waitJob(snapshot.active);
      } catch (e) {
        fail(message(e));
      }
      snapshot = await api<State>("api");
    }
    setData(snapshot);
    setSource((s) => (snapshot.profiles.some((p) => p.id === s && p.enabled) ? s : ""));
  }, []);
  useEffect(() => {
    void refresh().catch((e) => fail(message(e)));
  }, [refresh]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        (e.ctrlKey || e.metaKey) &&
        e.key.toLowerCase() === "k" &&
        !document.querySelector('[role="dialog"]')
      ) {
        e.preventDefault();
        search("");
        open(true);
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  function go(id: Page, add = false) {
    setPage(id);
    setCreate(add);
    setMobile(false);
    open(false);
    fail("");
  }
  async function logout() {
    try {
      await api("logout", {});
      exit();
    } catch (e) {
      fail(message(e));
    }
  }
  const sources = data?.profiles.filter((p) => p.kind === "storage" && p.enabled) || [];
  const current = sources.find((p) => p.id === source);
  function selectSource(id: string) {
    setSource(id === "all" ? "" : id);
    go("backups");
  }
  const sidebar = (
    <>
      <Brand />
      <button
        className="quick-search"
        onClick={() => {
          setMobile(false);
          search("");
          open(true);
        }}
      >
        <Search />
        Ara…<kbd>Ctrl K</kbd>
      </button>
      <nav aria-label="Ana menü">
        {["Çalışma alanı", "Profiller"].map((section, index) => (
          <section key={section}>
            <h2>{section}</h2>
            {pages.slice(index * 2, index * 2 + 2).map(({ id, label, icon: Icon }) => (
              <button key={id} aria-current={page === id ? "page" : undefined} onClick={() => go(id)}>
                <Icon />
                {label}
                {id === "backups" && data && (
                  <span className="ml-auto tabular-nums">{data.items.length}</span>
                )}
              </button>
            ))}
          </section>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="side-info">
          <Server />
          Etkin kaynaklar <b>{sources.length}</b>
        </div>
        <div className="side-info">
          <HardDrive />
          Etkin hedefler <b>{data?.targets.length ?? 0}</b>
        </div>
        <button onClick={logout}>
          <LogOut />
          Çıkış yap
        </button>
      </div>
    </>
  );
  return (
    <div className={cn("shell", folded && "folded")}>
      <aside className="sidebar">{sidebar}</aside>
      <Dialog open={mobile} onOpenChange={setMobile}>
        <DialogContent placement="left" className="sidebar mobile-sidebar">
          <DialogTitle className="sr-only">Menü</DialogTitle>
          <DialogDescription className="sr-only">KasaPG sayfaları</DialogDescription>
          {mobile && sidebar}
        </DialogContent>
      </Dialog>
      <main className="canvas">
        <header className="topbar">
          <Button
            variant="ghost"
            size="icon"
            className="desktop-toggle"
            aria-label="Kenar çubuğunu aç veya kapat"
            onClick={() => fold(!folded)}
          >
            <PanelLeft />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="mobile-toggle"
            aria-label="Menüyü aç"
            onClick={() => setMobile(true)}
          >
            <Menu />
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="scope" disabled={busy} aria-label="Yedek kaynağını seç">
                <span className="scope-dot" />
                <span className="truncate">{current?.name || "Tüm kaynaklar"}</span>
                <ChevronsUpDown />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start">
              <DropdownMenuLabel>Yedek kaynağı</DropdownMenuLabel>
              <DropdownMenuRadioGroup value={source || "all"} onValueChange={selectSource}>
                <DropdownMenuRadioItem value="all">Tüm kaynaklar</DropdownMenuRadioItem>
                {sources.map((s) => (
                  <DropdownMenuRadioItem key={s.id} value={s.id}>
                    {s.name}
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuRadioGroup>
            </DropdownMenuContent>
          </DropdownMenu>
          <div className="ml-auto flex items-center gap-1">
            <Button
              size="icon"
              variant="ghost"
              title="Ara"
              aria-label="Ara"
              onClick={() => {
                search("");
                open(true);
              }}
            >
              <Search />
            </Button>
            <Theme />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon" aria-label="Oturum menüsü">
                  <Avatar initials="KP" className="h-8" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuGroup>
                  <DropdownMenuLabel>KasaPG</DropdownMenuLabel>
                  <DropdownMenuItem onSelect={logout}>
                    <LogOut />
                    Çıkış yap
                  </DropdownMenuItem>
                </DropdownMenuGroup>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>
        <div className="content">
          {error && (
            <Notice error>
              {error}{" "}
              <Button variant="link" onClick={() => refresh().catch((e) => fail(message(e)))}>
                Tekrar dene
              </Button>
            </Notice>
          )}
          {data?.error && <Notice error>{data.error}</Notice>}
          {!data ? (
            !error && <Spinner />
          ) : page === "backups" ? (
            <Backups
              key={source}
              data={data}
              refresh={refresh}
              source={source}
              busy={busy}
              setBusy={setBusy}
              goSources={() => go("storage")}
              addSource={() => go("storage", true)}
            />
          ) : page === "history" ? (
            <HistoryPage />
          ) : (
            <Profiles key={page} data={data} refresh={refresh} kind={page} create={create} />
          )}
        </div>
      </main>
      {command && (
        <Modal title="Hızlı erişim" close={() => open(false)}>
          <div className="modal-body command">
            <SearchBox value={filter} onChange={search} label="Sayfa veya kaynak ara" />
            {pages
              .filter((p) => matches(p.label, filter))
              .map(({ id, label, icon: Icon }) => (
                <Button key={id} variant="ghost" onClick={() => go(id)}>
                  <Icon />
                  {label}
                </Button>
              ))}
            {sources
              .filter((s) => matches(s.name, filter))
              .map((s) => (
                <Button key={s.id} variant="ghost" disabled={busy} onClick={() => selectSource(s.id)}>
                  <Layers />
                  {s.name}
                </Button>
              ))}
            {![...pages.map((p) => p.label), ...sources.map((p) => p.name)].some((label) =>
              matches(label, filter),
            ) && <p>Sonuç bulunamadı.</p>}
          </div>
        </Modal>
      )}
    </div>
  );
}

function App() {
  const [session, set] = useState<Session>();
  const [error, fail] = useState("");
  useEffect(() => {
    void api<Session>("session")
      .then(set)
      .catch((e) => fail(message(e)));
    const expire = () => set({ active: false, setup: false });
    window.addEventListener("expired", expire);
    return () => window.removeEventListener("expired", expire);
  }, []);
  if (error)
    return (
      <main className="login">
        <Notice error>
          {error} <Button onClick={() => location.reload()}>Yenile</Button>
        </Notice>
      </main>
    );
  if (!session)
    return (
      <main className="login">
        <Spinner />
      </main>
    );
  return session.active ? (
    <Dashboard exit={() => set({ active: false, setup: false })} />
  ) : (
    <Login setup={session.setup} enter={() => set({ active: true, setup: false })} />
  );
}
// Radix adds a scroll lock stylesheet when opening dialogs.
const nonce = document.querySelector<HTMLScriptElement>("script[nonce]")?.nonce;
if (nonce) setNonce(nonce);
document.documentElement.classList.toggle("dark", localStorage.getItem("kasapg-theme") === "dark");
createRoot(document.getElementById("root")!).render(<App />);

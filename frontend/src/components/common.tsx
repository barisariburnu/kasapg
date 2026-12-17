import {
  ShieldAlert,
  CircleAlert,
  CheckCircle2,
  LoaderCircle,
  Search,
  X,
  ChevronDown,
  Archive,
} from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Dialog, DialogClose, DialogContent, DialogTitle, DialogDescription } from "./ui/dialog";
import { cn } from "@/lib/utils";

export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  const Icon = error ? CircleAlert : CheckCircle2;
  return (
    <div role={error ? "alert" : "status"} className={cn("notice", error && "error")}>
      <Icon />
      <span>{children}</span>
    </div>
  );
}
export function Spinner() {
  return <LoaderCircle aria-label="İşlem sürüyor" className="animate-spin" />;
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <Archive />
      <strong>{title}</strong>
      {children}
    </div>
  );
}
export function SearchBox({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (s: string) => void;
}) {
  return (
    <div className="input-group">
      <Search aria-hidden />
      <Input
        type="search"
        variant="plain"
        value={value}
        placeholder={label}
        aria-label={label}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
export function Select({ children, className, ...props }: ComponentProps<"select">) {
  return (
    <div className={cn("select-wrap", className)}>
      <select {...props}>{children}</select>
      <ChevronDown aria-hidden />
    </div>
  );
}
export function FieldGroup({ children }: { children: ReactNode }) {
  return <div className="field-group">{children}</div>;
}
export function Modal({
  title,
  subtitle,
  children,
  close,
  busy = false,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  close: () => void;
  busy?: boolean;
}) {
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !busy) close();
      }}
    >
      <DialogContent className="modal">
        <div className="modal-title">
          <div className="min-w-0">
            <DialogTitle className="text-page-title font-semibold">{title}</DialogTitle>
            <DialogDescription className={subtitle ? "text-muted-foreground mt-1" : "sr-only"}>
              {subtitle || title}
            </DialogDescription>
          </div>
          <DialogClose asChild>
            <Button size="icon" variant="ghost" aria-label="Kapat" disabled={busy}>
              <X />
            </Button>
          </DialogClose>
        </div>
        {children}
      </DialogContent>
    </Dialog>
  );
}

export function SuperuserConsent({
  checked,
  onChange,
  disabled,
  restore = false,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled: boolean;
  restore?: boolean;
}) {
  return (
    <div className="privilege-warning">
      <div className="flex items-center gap-2 font-semibold">
        <ShieldAlert />
        Süper kullanıcı yetkisi
      </div>
      <p>Bu rol tüm veritabanlarında tam yetkilidir. Yalnızca güvendiğiniz yedekleri kullanın.</p>
      <label>
        <input
          type="checkbox"
          checked={checked}
          disabled={disabled}
          onChange={(e) => onChange(e.currentTarget.checked)}
        />
        {restore
          ? "Bu aktarımı süper kullanıcıyla onaylıyorum."
          : "Bu hedefi süper kullanıcıyla kaydetmeyi onaylıyorum."}
      </label>
    </div>
  );
}

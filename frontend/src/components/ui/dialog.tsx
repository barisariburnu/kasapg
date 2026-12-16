import { Dialog as Primitive } from "radix-ui";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

export const Dialog = Primitive.Root;
export const DialogTrigger = Primitive.Trigger;
export const DialogTitle = Primitive.Title;
export const DialogDescription = Primitive.Description;
export const DialogClose = Primitive.Close;

const placements = {
  center:
    "top-1/2 left-1/2 max-h-[calc(100dvh-var(--page-padding)*2)] w-[calc(100%-var(--page-padding)*2)] max-w-command -translate-1/2 rounded-card border bg-popover text-popover-foreground",
  left: "inset-y-0 left-0 w-3/4 max-w-sidebar-mobile border-r bg-sidebar text-sidebar-foreground",
  right: "inset-y-0 right-0 w-full max-w-command border-l bg-background text-foreground",
  bottom:
    "inset-x-0 bottom-0 max-h-[calc(100dvh-var(--topbar-height))] rounded-t-card border-t bg-background text-foreground",
};

const motions = {
  none: undefined,
  "slide-from-left": "dialog-slide dialog-slide-from-left",
  "slide-from-right": "dialog-slide",
  "drawer-from-right": "dialog-slide dialog-slide-full",
  zoom: "dialog-zoom",
};

export function DialogContent({
  placement = "center",
  motion = "none",
  className,
  overlayClassName,
  ...props
}: ComponentProps<typeof Primitive.Content> & {
  placement?: keyof typeof placements;
  motion?: keyof typeof motions;
  overlayClassName?: string;
}) {
  return (
    <Primitive.Portal>
      <Primitive.Overlay
        className={cn(
          "fixed inset-0 z-40 bg-modal-backdrop backdrop-blur-xs",
          motion !== "none" && "dialog-backdrop-fade",
          motion === "drawer-from-right" && "dialog-drawer-backdrop",
          overlayClassName,
        )}
      />
      <Primitive.Content
        className={cn(
          "fixed z-50 min-h-0 overflow-y-auto outline-none",
          placements[placement],
          motions[motion],
          className,
        )}
        {...props}
      />
    </Primitive.Portal>
  );
}

export function DialogFooter({
  children,
  className,
  variant = "plain",
  stackOnMobile = false,
}: {
  children: ReactNode;
  className?: string;
  variant?: "plain" | "bordered";
  stackOnMobile?: boolean;
}) {
  const Component = variant === "bordered" ? "footer" : "div";

  return (
    <Component
      className={cn(
        "flex justify-end gap-2",
        variant === "bordered" && "flex-wrap border-t p-card",
        stackOnMobile && "max-sm:flex-col-reverse",
        className,
      )}
    >
      {children}
    </Component>
  );
}

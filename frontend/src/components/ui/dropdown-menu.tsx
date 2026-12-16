import { DropdownMenu as Primitive } from "radix-ui";
import { Check, ChevronRight } from "lucide-react";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export const DropdownMenu = Primitive.Root;
export const DropdownMenuTrigger = Primitive.Trigger;
export const DropdownMenuGroup = Primitive.Group;
export const DropdownMenuSub = Primitive.Sub;
export const DropdownMenuRadioGroup = Primitive.RadioGroup;

export function DropdownMenuLabel({ className, ...props }: ComponentProps<typeof Primitive.Label>) {
  return (
    <Primitive.Label
      data-slot="dropdown-menu-label"
      className={cn("px-2 py-1 text-caption text-muted-foreground", className)}
      {...props}
    />
  );
}

export function DropdownMenuSeparator({ className, ...props }: ComponentProps<typeof Primitive.Separator>) {
  return (
    <Primitive.Separator
      data-slot="dropdown-menu-separator"
      className={cn("my-1 h-hairline bg-border", className)}
      {...props}
    />
  );
}

export function DropdownMenuContent({
  className,
  sideOffset = 4,
  appearance = "default",
  ...props
}: ComponentProps<typeof Primitive.Content> & {
  appearance?: "default" | "compact";
}) {
  return (
    <Primitive.Portal>
      <Primitive.Content
        className={cn(
          "z-50 min-w-32 rounded-lg border bg-popover p-1 text-body text-popover-foreground shadow-card",
          appearance === "compact" && [
            "border-0 shadow-md ring-1 ring-foreground/10",
            "[&_[data-slot=dropdown-menu-label]]:px-1.5 [&_[data-slot=dropdown-menu-label]]:font-medium [&_[data-slot=dropdown-menu-label]]:text-(color:--muted-foreground-subtle)",
            "[&_[data-slot=dropdown-menu-item]]:gap-1.5 [&_[data-slot=dropdown-menu-item]]:px-1.5 [&_[data-slot=dropdown-menu-item]]:py-1",
            "[&_[data-slot=dropdown-menu-item]>svg]:size-icon [&_[data-slot=dropdown-menu-item]>svg]:shrink-0",
            "[&_[data-slot=dropdown-menu-item]:focus-visible]:outline-solid [&_[data-slot=dropdown-menu-item]:focus-visible]:-outline-offset-2",
            "[&_[data-slot=dropdown-menu-separator]]:-mx-1",
          ],
          className,
        )}
        sideOffset={sideOffset}
        {...props}
      />
    </Primitive.Portal>
  );
}

export function DropdownMenuItem({ className, ...props }: ComponentProps<typeof Primitive.Item>) {
  return (
    <Primitive.Item
      data-slot="dropdown-menu-item"
      className={cn(
        "flex min-h-control-small cursor-default items-center gap-2 rounded-md px-2 outline-none data-highlighted:bg-accent",
        className,
      )}
      {...props}
    />
  );
}

export function DropdownMenuCheckboxItem({
  className,
  children,
  ...props
}: ComponentProps<typeof Primitive.CheckboxItem>) {
  return (
    <Primitive.CheckboxItem
      className={cn(
        "relative flex min-h-control-small cursor-default items-center gap-2 rounded-md py-1 pr-2 pl-7 outline-none data-highlighted:bg-accent",
        className,
      )}
      {...props}
    >
      <Primitive.ItemIndicator className="absolute left-2">
        <Check aria-hidden="true" className="size-3.5" />
      </Primitive.ItemIndicator>
      {children}
    </Primitive.CheckboxItem>
  );
}

export function DropdownMenuRadioItem({
  className,
  children,
  ...props
}: ComponentProps<typeof Primitive.RadioItem>) {
  return (
    <Primitive.RadioItem
      className={cn(
        "relative flex min-h-control-small cursor-default items-center gap-2 rounded-md py-1 ps-2 pe-8 outline-none data-highlighted:bg-accent",
        className,
      )}
      {...props}
    >
      {children}
      <Primitive.ItemIndicator className="absolute end-2">
        <Check aria-hidden="true" className="size-3.5" />
      </Primitive.ItemIndicator>
    </Primitive.RadioItem>
  );
}

export function DropdownMenuSubTrigger({
  className,
  children,
  ...props
}: ComponentProps<typeof Primitive.SubTrigger>) {
  return (
    <Primitive.SubTrigger
      className={cn(
        "flex min-h-control-small cursor-default items-center gap-2 rounded-md px-2 outline-none data-highlighted:bg-accent data-[state=open]:bg-accent",
        className,
      )}
      {...props}
    >
      {children}
      <ChevronRight aria-hidden="true" className="ml-auto size-3.5 text-muted-foreground" />
    </Primitive.SubTrigger>
  );
}

export function DropdownMenuSubContent({ className, ...props }: ComponentProps<typeof Primitive.SubContent>) {
  return (
    <Primitive.Portal>
      <Primitive.SubContent
        className={cn(
          "z-50 min-w-36 rounded-lg border bg-popover p-1 text-body text-popover-foreground shadow-card",
          className,
        )}
        {...props}
      />
    </Primitive.Portal>
  );
}

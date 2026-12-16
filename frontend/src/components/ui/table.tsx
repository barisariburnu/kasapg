import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

type TablePartProps<Tag extends "table" | "tr" | "th" | "td"> = ComponentProps<Tag> & {
  variant?: "default" | "plain";
};

export function TableRegion({ className, label, ...props }: ComponentProps<"div"> & { label: string }) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className={cn("relative w-full overflow-x-auto", className)}
      {...props}
    />
  );
}

export function Table({ className, variant, ...props }: TablePartProps<"table">) {
  return (
    <table
      className={variant === "plain" ? className : cn("w-full caption-bottom text-body", className)}
      {...props}
    />
  );
}

export function TableRow({ className, variant, ...props }: TablePartProps<"tr">) {
  return (
    <tr
      className={
        variant === "plain" ? className : cn("border-b transition-colors hover:bg-muted/50", className)
      }
      {...props}
    />
  );
}

export function TableHead({ className, variant, ...props }: TablePartProps<"th">) {
  return (
    <th
      scope={variant === "plain" ? undefined : "col"}
      className={
        variant === "plain"
          ? className
          : cn(
              "px-card py-2 text-left align-middle text-caption font-medium text-muted-foreground",
              className,
            )
      }
      {...props}
    />
  );
}

export function TableCell({ className, variant, ...props }: TablePartProps<"td">) {
  return (
    <td
      className={variant === "plain" ? className : cn("px-card py-control-inset align-middle", className)}
      {...props}
    />
  );
}

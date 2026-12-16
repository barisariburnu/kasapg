import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

const variants = {
  plain: "",
  muted: "rounded-full bg-muted px-2 py-0.5",
  outline: "rounded-full border px-2 text-foreground",
};

type BadgeProps = ComponentProps<"span"> & { indicator?: ReactNode; variant?: keyof typeof variants };

export function Badge({ className, indicator, variant = "plain", children, ...props }: BadgeProps) {
  return (
    <span
      data-slot="badge"
      className={cn(
        "inline-flex shrink-0 items-center gap-control-gap whitespace-nowrap text-caption text-muted-foreground",
        variants[variant],
        className,
      )}
      {...props}
    >
      {indicator}
      {children}
    </span>
  );
}

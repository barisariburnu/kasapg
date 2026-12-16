import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export function Input({
  className,
  variant = "outline",
  ...props
}: ComponentProps<"input"> & {
  variant?: "outline" | "plain";
}) {
  return (
    <input
      data-slot="input"
      className={cn(
        variant === "outline" &&
          "h-control min-w-0 rounded-lg border border-input bg-outline-control px-control-inset text-body placeholder:text-muted-foreground disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}

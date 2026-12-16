import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

export function FieldLabel({ className, ...props }: ComponentProps<"label">) {
  return <label data-slot="field-label" className={cn("text-body font-medium", className)} {...props} />;
}

export function Field({
  label,
  htmlFor,
  children,
  className,
  labelClassName,
  variant = "default",
}: {
  label: ReactNode;
  htmlFor: string;
  children: ReactNode;
  className?: string;
  labelClassName?: string;
  variant?: "default" | "dialog";
}) {
  return (
    <div className={cn("grid min-w-0", variant === "dialog" ? "gap-2" : "gap-1.5", className)}>
      <FieldLabel className={cn(variant === "dialog" && "leading-none", labelClassName)} htmlFor={htmlFor}>
        {label}
      </FieldLabel>
      {children}
    </div>
  );
}

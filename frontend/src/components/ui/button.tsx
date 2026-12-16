import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "control-focus inline-flex shrink-0 items-center justify-center gap-control-gap whitespace-nowrap rounded-lg border border-transparent text-body font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-icon [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/80",
        destructive: "bg-destructive text-destructive-foreground hover:underline",
        "destructive-icon":
          "bg-destructive/10 text-destructive hover:bg-destructive/20 dark:bg-destructive/20 dark:hover:bg-destructive/30",
        outline:
          "border-input bg-outline-control text-foreground hover:bg-(--outline-control-hover) dark:focus-visible:border-input",
        selection: "border-border choice-card-surface text-foreground",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/80",
        ghost: "text-foreground hover:bg-accent",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "h-control px-control-inset",
        sm: "h-control-small rounded-md px-2",
        icon: "size-control",
        "icon-sm": "size-control-small rounded-md",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

type ButtonStyle = VariantProps<typeof buttonVariants>;
type ButtonProps = ComponentProps<"button"> &
  Omit<ButtonStyle, "variant"> & {
    asChild?: boolean;
    variant?: ButtonStyle["variant"] | "plain";
  };

export function Button({ className, variant, size, asChild, type, ...props }: ButtonProps) {
  const Component = asChild ? Slot.Root : "button";

  return (
    <Component
      data-slot="button"
      className={variant === "plain" ? className : cn(buttonVariants({ variant, size }), className)}
      type={asChild ? undefined : (type ?? "button")}
      {...props}
    />
  );
}

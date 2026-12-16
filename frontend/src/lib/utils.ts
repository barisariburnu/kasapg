import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

const merge = extendTailwindMerge({
  extend: {
    theme: {
      spacing: [
        "page",
        "card",
        "grid",
        "control",
        "control-small",
        "control-large",
        "topbar",
        "sidebar",
        "sidebar-icon",
        "content",
        "table",
        "hairline",
        "control-gap",
        "control-inset",
        "icon",
        "dot",
        "sidebar-mobile",
        "shell",
        "command",
      ],
    },
    classGroups: {
      "font-size": [
        {
          text: [
            "page-title",
            "card-title",
            "stat",
            "body",
            "caption",
            "sort-control",
            "detail",
            "avatar-initials",
          ],
        },
      ],
      rounded: [{ rounded: ["card"] }],
      shadow: [{ shadow: ["card"] }],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return merge(clsx(inputs));
}

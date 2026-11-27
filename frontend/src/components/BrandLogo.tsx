import { cn } from "@/lib/utils";

/**
 * Marchio CTRL Solution sensibile al tema: variante scura sul tema scuro (`data-theme=dark`),
 * variante chiara su quello chiaro. Entrambe le immagini sono montate e mostrate via CSS in
 * base all'attributo `data-theme` (impostato da `applyTheme`), così il cambio tema è immediato
 * e senza riflash. `variant="icon"` usa il solo tasto CTRL quando lo spazio è ridotto.
 */
export function BrandLogo({
  variant = "logo",
  className,
  alt = "CTRL Solution",
}: {
  variant?: "logo" | "icon";
  className?: string;
  alt?: string;
}) {
  const light = variant === "icon" ? "/brand/icon.svg" : "/brand/logo-light.svg";
  const dark = variant === "icon" ? "/brand/icon-dark.svg" : "/brand/logo-dark.svg";
  return (
    <span className={cn("inline-flex items-center", className)}>
      {/* `shrink-0`: dentro un contenitore flex con una larghezza massima l'immagine si
          comprimerebbe in larghezza mantenendo l'altezza, deformando il marchio. */}
      <img
        src={light}
        alt={alt}
        className="hidden h-full w-auto shrink-0 [html[data-theme='light']_&]:block"
      />
      <img
        src={dark}
        alt={alt}
        className="block h-full w-auto shrink-0 [html[data-theme='light']_&]:hidden"
      />
    </span>
  );
}

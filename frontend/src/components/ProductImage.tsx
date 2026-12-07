import { memo } from "react";
import { productImage } from "../lib/productImages";

interface Props {
  sku: string;
  name: string;
  size?: "md" | "sm";
}

/** 4:3 image well on the card tint. Gift cards have no photo and render as
 *  a branded card instead. */
function ProductImageImpl({ sku, name, size = "md" }: Props) {
  if (sku.startsWith("gift-card")) {
    return (
      <div className={`img-well img-well-${size} giftcard`} aria-label={name}>
        <span className="giftcard-brand">{name.split(" ")[0]}</span>
        <span className="giftcard-value">{name.replace(/^.*?(₹[\d,]+).*$/, "$1")}</span>
      </div>
    );
  }
  const img = productImage(sku);
  return (
    <div className={`img-well img-well-${size}`}>
      {img ? (
        <img src={img.src} alt={name} loading="lazy" decoding="async" className={`fit-${img.fit}`} />
      ) : (
        <span className="img-missing">{name}</span>
      )}
    </div>
  );
}

export const ProductImage = memo(ProductImageImpl);

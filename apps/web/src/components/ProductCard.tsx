import { isSafeHttpUrl, type Product } from "@salesagent/api-types";
import { formatMoney, useLang } from "../i18n";

export function ProductCard({ product }: { product: Product }) {
  const { lang } = useLang();
  return (
    <article className="product-card" aria-label={product.name}>
      <h4>{product.name}</h4>
      <p className="price">
        <strong>{formatMoney(product.price, product.currency, lang)}</strong>
        {product.compareAtPrice !== undefined && (
          <s className="compare">{formatMoney(product.compareAtPrice, product.currency, lang)}</s>
        )}
      </p>
      {isSafeHttpUrl(product.checkoutUrl) && (
        <a className="button" href={product.checkoutUrl} target="_blank" rel="noopener noreferrer">
          Buy Now
        </a>
      )}
    </article>
  );
}

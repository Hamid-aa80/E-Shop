import { Link } from "react-router-dom";
function ProductCard({ product }) {
  const BASE_URL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
  return (
    <Link to={`/product/${product.id}`}>
      <div className="bg-[#85ced1] rounded-xl shadow-md hover:shadow-lg hover:scale-[1.02] transition-transform p-4 cursor-pointer">
        {product.image && (
          <img
            src={`${BASE_URL}${product.image}`}
            alt={product.name}
            className="w-full h-48 object-cover rounded-lg mb-4"
          />
        )}
        <h2 className="text-lg font-semibold text-gray-800 truncate">
          {product.name}
        </h2>
        <p className="text-gray-700 font-medium">£{product.price}</p>
      </div>
    </Link>
  );
}

export default ProductCard;

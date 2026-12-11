import { useState, useEffect } from "react";
import ProductCard from "../../components/productCard.jsx";

function ProductList() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const BASE_URL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
  useEffect(() => {
    fetch(`${BASE_URL}/api/products/`)
      .then((response) => {
        if (!response.ok) {
          throw new Error("failed to fetch products");
        }
        return response.json();
      })
      .then((data) => {
        setProducts(data);
        setLoading(false);
      })
      .catch((error) => {
        setError(error.message);
        setLoading(false);
      });
  }, [BASE_URL]);
  if (loading) {
    return <div className="text-white">Loading...</div>;
  }
  if (error) {
    return <div className="text-white">Error: {error}</div>;
  }
  return (
    <div className="min-h-screen">
      <h1 className="text-3xl font-bold text-center py-6 bg-white shadow-md">
        Product List
      </h1>
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6 p-6">
        {products.length > 0 ? (
          products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))
        ) : (
          <p className="text-center col-span-full text-white">No products available</p>
        )}
      </div>
    </div>
  );
}
export default ProductList;

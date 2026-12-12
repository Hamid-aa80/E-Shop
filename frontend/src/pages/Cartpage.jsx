import { useCart } from "../context/CartContext.jsx";
import { Link } from "react-router-dom";

function Cartpage() {
  const { cartItems, total, cartError, removeFromCart, updateQuantity } = useCart();
  const BASEURL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
  console.log("cartItems", cartItems);

  return (
    <div className="pt-20 min-h-screen p-8">
      <h1 className="text-3xl font-bold mb-6 text-center text-white">Your Cart</h1>
      {cartError && <p role="alert" className="text-red-300 text-center">{cartError}</p>}
      {cartItems.length === 0 ? (
        <p className="text-center text-white">Your cart is empty.</p>
      ) : (
        <div className="max-w-4xl mx-auto bg-white p-6 rounded-lg shadow-md">
          {cartItems.map((item) => (
            <div
              key={item.id}
              className="flex items-center justify-between mb-4"
            >
              <div className="flex items-center gap-4">
                {item.product_image && (
                  <img
                    src={item.product_image.startsWith("http") ? item.product_image : `${BASEURL}${item.product_image}`}
                    alt={item.product_name}
                    className="w-20 h-20 object-cover rounded"
                  />
                )}
              </div>
              <div>
                <h2 className="text-lg font-semibold">{item.product_name}</h2>
                <p className="text-gray-600">£{item.product_price}</p>
              </div>
              <div className="flex items-center gap-3">
                <button
                  className="bg-gray-300 px-3 py-1 rounded"
                  onClick={() => updateQuantity(item.id, item.quantity - 1)}
                >
                  -
                </button>
                <span>{item.quantity}</span>
                <button
                  className="bg-gray-300 px-3 py-1 rounded"
                  onClick={() => updateQuantity(item.id, item.quantity + 1)}
                >
                  +
                </button>
                <button
                  className="bg-red-500"
                  onClick={() => removeFromCart(item.id)}
                >
                  Remove
                </button>
              </div>
            </div>
          ))}
          <div className="border-t pt-4 mt-4 flex justify-between text-center">
            <h2 className="text-xl font-bold">Total:</h2>
            <p className="text-xl font-semibold">£{total.toFixed(2)}</p>
            <Link
              to="/checkout"
              className="bg-blue-600 text-white px-4 py-2 rounded"
            >
              Proceed to Checkout
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}

export default Cartpage;

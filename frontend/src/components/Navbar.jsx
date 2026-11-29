import { Link, useNavigate } from "react-router-dom";
import { useCart } from "../context/CartContext.jsx";
import { clearToken, getAccessToken } from "../context/CartContext.jsx";

function Navbar() {
  const { cartItems } = useCart();
  const navigate = useNavigate();
  const cartCount = cartItems.reduce((total, item) => total + item.quantity, 0);
  const isLoggedIn = !!getAccessToken();
  const handleLogout = () => {
    clearToken();
    navigate("/login");
  };
  return (
    <nav className="bg-white shadow-md px-6 py-4 flex justify-between items-center">
      <Link to="/" className="text-2xl font-bold text-gray-800">
        E-Shop
      </Link>
      <div className="flex items-center gap-6">
      {/* Login/Signup or Logout */}
        {!isLoggedIn ? (
          <>
            <Link to="/login" className="text-gray-800 hover:text-gray-600 font-medium">
              Login
            </Link>
            <Link to="/signup" className="text-gray-800 hover:text-gray-600 font-medium">
              Signup
            </Link>
          </>
        ) : (
          <button
            onClick={handleLogout}
            className="text-gray-800 hover:text-gray-600 font-medium"
          >
            Logout
          </button>
        )}
      </div>
      <Link
        to="/cart"
        className="text-gray-800 hover:text-gray-600 font-medium"
      >
        Cart
        {cartCount > 0 &&
          ` (
          <span className='absolute -top-2 -right-3 bg-red-500 text-white text-xs font-bold rounded-full h-5 w-5 flex items-center justify-center'>
            {cartCount}
          </span>
          )`}
      </Link>
      {isLoggedIn && (
        <button
          onClick={handleLogout}
          className="text-gray-800 hover:text-gray-600 font-medium ml-4"
        >
          Logout
        </button>
      )}
    </nav>
  );
}

export default Navbar;

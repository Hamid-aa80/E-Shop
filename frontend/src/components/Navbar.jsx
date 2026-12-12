import { Link, useLocation, useNavigate } from "react-router-dom";
import { useCart } from "../context/CartContext.jsx";
import { logout, useAuth } from "../utils/auth";

function Navbar() {
  const { cartItems } = useCart();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const cartCount = cartItems.reduce((total, item) => total + item.quantity, 0);
  const { status: authStatus } = useAuth();
  const isLoggedIn = authStatus === "authenticated";
  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login");
    } catch (error) {
      console.error("Logout failed:", error);
      alert("Unable to sign out. Please try again.");
    }
  };
  return (
    <nav className="bg-[#85ced1] shadow-md px-6 py-4 flex flex-wrap justify-between items-center gap-x-6 gap-y-3">
      <Link to="/" className="flex items-center gap-2 text-2xl font-bold text-gray-800">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-7 w-7 text-blue-800"
          aria-hidden="true"
        >
          <circle cx="9" cy="21" r="1" />
          <circle cx="20" cy="21" r="1" />
          <path d="M1 1h4l2.7 13.4a2 2 0 0 0 2 1.6h9.7a2 2 0 0 0 2-1.6L23 6H6" />
        </svg>
        E-Shop
      </Link>
      {pathname === "/" && (
        <h1 className="order-last w-full text-center text-2xl font-bold text-gray-800 sm:order-none sm:w-auto">
          Product List
        </h1>
      )}
      <div className="flex items-center gap-6">
        {!isLoggedIn ? (
          <>
            <Link to="/login" className="text-gray-800 hover:text-gray-700 font-medium">
              Login
            </Link>
            <Link to="/signup" className="text-gray-800 hover:text-gray-700 font-medium">
              Signup
            </Link>
          </>
        ) : (
          <>
            <Link to="/orders" className="font-medium text-gray-800 hover:text-gray-700">
              Your orders
            </Link>
            <button
              onClick={handleLogout}
              className="font-medium text-gray-800 hover:text-gray-700"
            >
              Logout
            </button>
          </>
        )}
        <Link
          to="/cart"
          className="relative inline-flex items-center gap-2 font-medium text-gray-800 hover:text-gray-700"
        >
          <svg
            aria-hidden="true"
            className="h-6 w-6"
            fill="none"
            stroke="currentColor"
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth="2"
            viewBox="0 0 24 24"
          >
            <path d="M3 3h2l2.4 11.4a2 2 0 0 0 2 1.6h8.8a2 2 0 0 0 2-1.6L22 7H6" />
            <circle cx="10" cy="20" r="1" />
            <circle cx="18" cy="20" r="1" />
          </svg>
          Cart
          {cartCount > 0 && (
            <span className="absolute -top-2 -right-3 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-500 px-1 text-xs font-bold text-white">
              {cartCount}
            </span>
          )}
        </Link>
      </div>
    </nav>
  );
}

export default Navbar;

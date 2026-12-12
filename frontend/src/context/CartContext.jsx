import { createContext, useState, useContext, useEffect, useCallback } from "react";
import { authFetch, getAuthVersion, useAuth } from "../utils/auth";

const CartContext = createContext();

export const CartProvider = ({ children }) => {
  const BASEURL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
  const [cartItems, setCartItems] = useState([]);
  const [total, setTotal] = useState(0);
  const auth = useAuth();
  const [cartVersion, setCartVersion] = useState(-1);
  const [cartError, setCartError] = useState({ version: -1, message: "" });

  //Fetch Cart from BE
  const fetchCart = useCallback(async () => {
    if (auth.status !== "authenticated") return;
    const version = auth.version;

    try {
      const res = await authFetch(`${BASEURL}/api/cart/`);
      if (!res.ok) throw new Error(`Failed to fetch cart: ${res.status}`);

      const data = await res.json();
      if (version !== getAuthVersion()) return;
      setCartItems(data.items);
      setTotal(Number(data.total));
      setCartVersion(version);
    } catch (error) {
      console.error("Failed to fetch cart:", error);
      if (version === getAuthVersion()) setCartError({ version, message: "Unable to load your cart." });
    }
  }, [BASEURL, auth]);

  useEffect(() => {
    if (auth.status === "authenticated") fetchCart();
  }, [auth, fetchCart]);
  //Add product to cart
  const addToCart = async (product) => {
    const version = auth.version;
    setCartError({ version, message: "" });
    try {
      const response = await authFetch(`${BASEURL}/api/cart/add/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ product_id: product.id }),
      });
      if (!response.ok) throw new Error(`Cart request failed: ${response.status}`);
      await fetchCart();
      return true;
    } catch (error) {
      console.error("Error adding to cart:", error);
      if (version === getAuthVersion()) setCartError({ version, message: "Unable to add this product to your cart." });
      return false;
    }
  };

  //Remove product from cart
  const removeFromCart = async (itemId) => {
    const version = auth.version;
    setCartError({ version, message: "" });
    try {
      const response = await authFetch(`${BASEURL}/api/cart/remove/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ item_id: itemId }),
      });
      if (!response.ok) throw new Error(`Cart request failed: ${response.status}`);
      await fetchCart();
    } catch (error) {
      console.error("Error removing from cart:", error);
      if (version === getAuthVersion()) setCartError({ version, message: "Unable to remove this item." });
    }
  };

  //Update Quantity
  const updateQuantity = async (itemId, quantity) => {
    if (quantity < 1) {
      await removeFromCart(itemId);
      return;
    }
    const version = auth.version;
    setCartError({ version, message: "" });
    try {
      const response = await authFetch(`${BASEURL}/api/cart/update/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ item_id: itemId, quantity: quantity }),
      });
      if (!response.ok) throw new Error(`Cart request failed: ${response.status}`);
      await fetchCart();
    } catch (error) {
      console.error("Error updating quantity:", error);
      if (version === getAuthVersion()) setCartError({ version, message: "Unable to update this item." });
    }
  };


  const clearCart = () => {
    setCartItems([]);
    setTotal(0);
    setCartVersion(auth.version);
  }
  return (
    <CartContext.Provider
      value={{ cartItems: cartVersion === auth.version && auth.status === "authenticated" ? cartItems : [],
        total: cartVersion === auth.version && auth.status === "authenticated" ? total : 0,
        cartError: cartError.version === auth.version ? cartError.message : "",
        addToCart, removeFromCart, updateQuantity, clearCart }}
    >
      {children}
    </CartContext.Provider>
  );
};

export const useCart = () => useContext(CartContext);

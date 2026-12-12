import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { authFetch } from "../utils/auth";
import { useCart } from "../context/CartContext";

function CheckoutPage() {
  const BASEURL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
  const navigate = useNavigate();
  const { cartItems, total, clearCart } = useCart();

  const [form, setForm] = useState({
    name: "",
    phone: "",
    address: "",
    payment_method: "COD",
  });

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  const [paypalAvailable, setPaypalAvailable] = useState(false);
  const [paypalCheckFailed, setPaypalCheckFailed] = useState(false);

  useEffect(() => {
    let active = true;
    fetch(`${BASEURL}/api/payments/configuration/`)
      .then((response) => {
        if (!response.ok) throw new Error("Unable to check payment configuration.");
        return response.json();
      })
      .then((configuration) => {
        if (active) setPaypalAvailable(configuration.paypal?.configured === true);
      })
      .catch(() => {
        if (active) setPaypalCheckFailed(true);
      });

    return () => {
      active = false;
    };
  }, [BASEURL]);

  const handleChange = (e) => {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage("");
    try {
      const res = await authFetch(`${BASEURL}/api/orders/create/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(form),
      });
      const data = await res.json();
      if (res.ok) {
        clearCart();
        if (form.payment_method === "CreditCard") {
          if (!data.checkout_url) {
            setMessage("The order was created, but Stripe did not return a checkout link.");
            return;
          }
          window.location.assign(data.checkout_url);
          return;
        }
        if (form.payment_method === "PayPal") {
          if (!data.checkout_url) {
            setMessage("The order was created, but PayPal did not return an approval link.");
            return;
          }
          window.location.assign(data.checkout_url);
          return;
        }
        navigate("/orders", {
          state: {
            message: `Order #${data.order_id} placed successfully.`,
            note: "Payment is due in cash when your order is delivered. You can cancel within 24 hours.",
          },
        });
      } else {
        setMessage(
          data.error || Object.values(data).flat().join(" ") ||
            "Failed to place order. Please try again.",
        );
      }
    } catch {
      setMessage("An error occurred. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex justify-center items-center p-6">
      <div className="bg-white p-8 rounded-2xl shadow-lg w-full max-w-md">
        <h1 className="text-3xl font-bold text-center mb-6">Checkout</h1>
        <div className="mb-6 rounded-lg bg-gray-50 p-4">
          <h2 className="font-semibold">Order summary</h2>
          <p className="mt-1 text-sm text-gray-600">
            {cartItems.reduce((count, item) => count + item.quantity, 0)} items
          </p>
          <p className="mt-2 text-lg font-bold">Total: £{Number(total).toFixed(2)}</p>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="text"
            name="name"
            placeholder="Full Name"
            value={form.name}
            onChange={handleChange}
            required
            autoComplete="name"
            className="w-full rounded-lg border p-2"
          />
          <textarea
            name="address"
            placeholder="Full Address"
            value={form.address}
            onChange={handleChange}
            required
            autoComplete="street-address"
            className="w-full rounded-lg border p-2"
          />
          <input
            type="tel"
            name="phone"
            placeholder="Phone Number"
            value={form.phone}
            onChange={handleChange}
            required
            autoComplete="tel"
            className="w-full rounded-lg border p-2"
          />
          <fieldset className="space-y-2">
            <legend className="font-semibold">Payment method</legend>
            <label className="flex items-center gap-3 rounded-lg border p-3">
              <input
                type="radio"
                name="payment_method"
                value="COD"
                checked={form.payment_method === "COD"}
                onChange={handleChange}
                className="accent-blue-600"
              />
              <span>Cash on delivery</span>
            </label>
            <label className="flex items-center gap-3 rounded-lg border p-3">
              <input
                type="radio"
                name="payment_method"
                value="CreditCard"
                checked={form.payment_method === "CreditCard"}
                onChange={handleChange}
                className="accent-blue-600"
              />
              <span>Pay securely with Stripe</span>
            </label>
            {paypalAvailable && (
              <label className="flex items-center gap-3 rounded-lg border p-3">
                <input
                  type="radio"
                  name="payment_method"
                  value="PayPal"
                  checked={form.payment_method === "PayPal"}
                  onChange={handleChange}
                  className="accent-blue-600"
                />
                <span>Pay with PayPal</span>
              </label>
            )}
          </fieldset>
          {paypalCheckFailed && (
            <p className="text-sm text-red-700" role="alert">
              PayPal availability could not be checked. Refresh the page to retry.
            </p>
          )}
          <button
            type="submit"
            disabled={loading || cartItems.length === 0}
            className="w-full rounded-lg bg-blue-600 p-2 text-white transition duration-300 hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading
              ? "Processing..."
              : form.payment_method === "COD"
                ? "Place order"
                : form.payment_method === "PayPal"
                  ? "Continue to PayPal"
                  : "Continue to Stripe"}
          </button>
          {message && (
            <p className="mt-4 text-center font-semibold text-red-700" role="alert">
              {message}
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
export default CheckoutPage;

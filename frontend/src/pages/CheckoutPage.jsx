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
  const [paymentSetup, setPaymentSetup] = useState(null);

  useEffect(() => {
    let active = true;
    const checkPaymentSetup = async () => {
      try {
        const response = await authFetch(`${BASEURL}/api/payments/configuration/`);
        if (!response.ok) throw new Error("Unable to check payment configuration.");
        const configuration = await response.json();
        if (active) setPaymentSetup(configuration);
      } catch {
        if (active) setPaymentSetup({ error: true });
      }
    };

    checkPaymentSetup();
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
    const provider = {
      CreditCard: "stripe",
      PayPal: "paypal",
    }[form.payment_method];
    if (provider && !paymentSetup?.[provider]?.configured) {
      const missing = paymentSetup?.[provider]?.missing_settings?.join(", ");
      setMessage(
        paymentSetup?.error
          ? "Payment settings could not be checked. Online payment is unavailable."
          : `${provider === "stripe" ? "Stripe" : "PayPal"} settings are incomplete${
              missing ? `: configure ${missing}` : ""
            }.`,
      );
      return;
    }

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
        if (data.checkout_url) {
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
    <div className="min-h-screen bg-gray-100 flex justify-center items-center p-6">
      <div className="bg-white p-8 rounded-2xl shadow-lg w-full max-w-md">
        <h1 className="text-3xl font-bold text-center mb-6">Checkout</h1>
        <div className="mb-6 rounded-lg bg-gray-50 p-4">
          <h2 className="font-semibold">Order summary</h2>
          <p className="mt-1 text-sm text-gray-600">
            {cartItems.reduce((count, item) => count + item.quantity, 0)} items
          </p>
          <p className="mt-2 text-lg font-bold">Total: ${Number(total).toFixed(2)}</p>
        </div>
        {!paymentSetup ? (
          <p className="mb-4 text-sm text-gray-600" role="status">
            Checking online payment settings...
          </p>
        ) : paymentSetup.error ? (
          <p className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" role="alert">
            Online payment settings could not be checked. Online payment methods are
            unavailable until their configuration can be verified.
          </p>
        ) : (
          ["stripe", "paypal"].map((provider) => {
            const configuration = paymentSetup[provider];
            if (configuration.configured) return null;
            const providerName = provider === "stripe" ? "Stripe" : "PayPal";
            return (
              <p
                key={provider}
                className="mb-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900"
                role="status"
              >
                {providerName} settings are incomplete. Configure{" "}
                {configuration.missing_settings.join(", ")} to enable this method.
              </p>
            );
          })
        )}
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
            {[
              { value: "COD", label: "Cash on delivery" },
              { value: "CreditCard", label: "Credit or debit card — secure Stripe checkout", provider: "stripe" },
              { value: "PayPal", label: "PayPal — secure PayPal checkout", provider: "paypal" },
            ].map(({ value, label, provider }) => {
              const providerAvailable = !provider
                || Boolean(paymentSetup?.[provider]?.configured);
              return (
                <label
                  key={value}
                  className={`flex items-center gap-3 rounded-lg border p-3 ${
                    providerAvailable ? "cursor-pointer" : "cursor-not-allowed opacity-60"
                  }`}
                >
                  <input
                    type="radio"
                    name="payment_method"
                    value={value}
                    checked={form.payment_method === value}
                    onChange={handleChange}
                    disabled={!providerAvailable}
                    className="accent-blue-600"
                  />
                  <span>
                    {label}
                    {provider && !paymentSetup?.[provider]?.configured
                      ? " (settings incomplete)"
                      : ""}
                    {value === "CreditCard" && paymentSetup?.stripe?.test_mode && (
                      <span className="block text-sm text-gray-600">
                        Pay on Stripe's page with test card 4242 4242 4242 4242,
                        any future expiry, any CVC.
                      </span>
                    )}
                  </span>
                </label>
              );
            })}
          </fieldset>
          <button
            type="submit"
            disabled={loading || cartItems.length === 0}
            className="w-full rounded-lg bg-blue-600 p-2 text-white transition duration-300 hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading
              ? "Processing..."
              : form.payment_method === "COD"
                ? "Place order"
                : "Continue to secure payment"}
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

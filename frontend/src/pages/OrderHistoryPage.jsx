import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { authFetch } from "../utils/auth";

function OrderHistoryPage() {
  const BASEURL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
  const location = useLocation();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancellingOrder, setCancellingOrder] = useState(null);
  const [message, setMessage] = useState(location.state?.message ?? "");

  const loadOrders = useCallback(async () => {
    try {
      const response = await authFetch(`${BASEURL}/api/orders/`);
      if (!response.ok) throw new Error("Unable to load your order history.");
      setOrders(await response.json());
    } catch (loadError) {
      setError(loadError.message || "Unable to load your order history.");
    } finally {
      setLoading(false);
    }
  }, [BASEURL]);

  useEffect(() => {
    const query = new URLSearchParams(location.search);
    const payment = query.get("payment");
    const orderId = query.get("order_id");
    const sessionId = query.get("session_id");

    const finishPayment = async () => {
      try {
        if (payment === "cancelled") {
          setMessage("Payment was cancelled. Your order remains unpaid.");
          await loadOrders();
          return;
        }
        if (!orderId || !/^\d+$/.test(orderId)) {
          await loadOrders();
          return;
        }

        let response;
        if (payment === "stripe" && sessionId) {
          response = await authFetch(
            `${BASEURL}/api/orders/${orderId}/payment/stripe/confirm/?session_id=${encodeURIComponent(sessionId)}`,
            { method: "POST" },
          );
        } else if (payment === "paypal") {
          response = await authFetch(
            `${BASEURL}/api/orders/${orderId}/payment/paypal/capture/`,
            { method: "POST" },
          );
        } else {
          await loadOrders();
          return;
        }

        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Unable to confirm payment.");
        setMessage(
          data.payment_status === "paid"
            ? `Payment successful. Order #${orderId} is confirmed.`
            : `Payment for order #${orderId} is still pending.`,
        );
        await loadOrders();
      } catch (paymentError) {
        setError(paymentError.message || "Unable to confirm payment.");
        await loadOrders();
      }
    };

    finishPayment();
  }, [BASEURL, loadOrders, location.search]);

  const cancelOrder = async (orderId) => {
    setCancellingOrder(orderId);
    setError("");
    setMessage("");
    try {
      const response = await authFetch(`${BASEURL}/api/orders/${orderId}/cancel/`, {
        method: "POST",
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Unable to cancel this order.");
      }
      setOrders((currentOrders) =>
        currentOrders.map((order) => (order.id === orderId ? data : order)),
      );
      setMessage(`Order #${orderId} was cancelled.`);
    } catch (cancelError) {
      setError(cancelError.message || "Unable to cancel this order.");
    } finally {
      setCancellingOrder(null);
    }
  };

  return (
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-10 text-white">
      <h1 className="mb-6 text-3xl font-bold">Your order activity</h1>
      {message && (
        <div
          className="mb-4 rounded-lg border border-green-300 bg-green-50 p-4 text-green-800"
          role="status"
        >
          <p className="font-semibold">&#10003; {message}</p>
          {location.state?.note && <p className="mt-1 text-sm">{location.state.note}</p>}
        </div>
      )}
      {error && <p className="mb-4 font-semibold text-white" role="alert">{error}</p>}
      {loading ? (
        <p role="status">Loading your order history...</p>
      ) : error && orders.length === 0 ? (
        <button
          type="button"
          onClick={() => {
            setError("");
            setLoading(true);
            loadOrders();
          }}
          className="rounded-lg border bg-white px-4 py-2 font-medium text-gray-900 hover:bg-gray-50"
        >
          Try loading your history again
        </button>
      ) : orders.length === 0 ? (
        <section className="rounded-xl bg-white p-6 text-gray-900 shadow">
          <p>You have not placed any orders yet.</p>
          <Link className="mt-4 inline-block text-blue-700 underline" to="/">
            Browse products
          </Link>
        </section>
      ) : (
        <div className="space-y-5">
          {orders.map((order) => (
            <article key={order.id} className="rounded-xl bg-white p-6 text-gray-900 shadow">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-semibold">Order #{order.id}</h2>
                  <p className="text-sm text-gray-600">
                    Placed {new Date(order.created_at).toLocaleString()}
                  </p>
                </div>
                <span
                  className={`rounded-full px-3 py-1 text-sm font-medium ${
                    order.status === "cancelled"
                      ? "bg-red-100 text-red-800"
                      : "bg-green-100 text-green-800"
                  }`}
                >
                  {order.status === "cancelled"
                    ? "Cancelled"
                    : order.payment_method !== "COD" && order.payment_status === "pending"
                      ? "Awaiting payment"
                      : order.payment_status === "failed"
                        ? "Payment failed"
                        : "Placed"}
                </span>
              </div>

              <ul className="my-4 divide-y">
                {order.items.map((item) => (
                  <li key={item.id} className="flex justify-between gap-4 py-2">
                    <span>{item.product_name} × {item.quantity}</span>
                    <span>£{Number(item.subtotal).toFixed(2)}</span>
                  </li>
                ))}
              </ul>

              <dl className="grid gap-2 text-sm sm:grid-cols-2">
                <div>
                  <dt className="font-semibold">Payment method</dt>
                  <dd>
                    {order.payment_method === "COD"
                      ? "Cash on delivery"
                      : order.payment_method === "CreditCard"
                        ? "Stripe"
                        : "PayPal"}
                    {" — "}
                    {order.payment_status === "paid"
                      ? "Paid"
                      : order.payment_status === "refunded"
                        ? "Refunded"
                        : order.payment_status === "failed"
                          ? "Payment failed"
                          : order.payment_method === "COD"
                            ? "Due on delivery"
                            : "Payment pending"}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold">Delivery address</dt>
                  <dd>{order.name}, {order.address}</dd>
                </div>
                <div>
                  <dt className="font-semibold">Phone</dt>
                  <dd>{order.phone}</dd>
                </div>
                <div>
                  <dt className="font-semibold">Total</dt>
                  <dd className="font-bold">£{Number(order.total_amount).toFixed(2)}</dd>
                </div>
              </dl>

              {order.cancelled_at && (
                <p className="mt-4 text-sm text-gray-600">
                  Cancelled {new Date(order.cancelled_at).toLocaleString()}
                </p>
              )}
              {order.can_cancel && (
                <button
                  type="button"
                  onClick={() => cancelOrder(order.id)}
                  disabled={cancellingOrder === order.id}
                  className="mt-5 rounded-lg border border-red-600 px-4 py-2 font-medium text-red-700 hover:bg-red-50 disabled:opacity-60"
                >
                  {cancellingOrder === order.id ? "Cancelling..." : "Cancel order"}
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </main>
  );
}

export default OrderHistoryPage;

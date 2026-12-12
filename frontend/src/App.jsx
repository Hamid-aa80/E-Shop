import { BrowserRouter as Router, Route, Routes } from "react-router-dom";
import { useEffect } from "react";
import ProductList from "./pages/productList";
import ProductDetail from "./pages/productDetaills";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import ScrollToTop from "./components/ScrollToTop";
import Cartpage from "./pages/Cartpage";
import CheckoutPage from "./pages/CheckoutPage";
import PrivateRoute from "./components/privateRouter";
import Login from "./pages/Login";
import Signup from "./pages/Singup";
import OrderHistoryPage from "./pages/OrderHistoryPage";
import { initializeAuth } from "./utils/auth";

function App() {
 useEffect(() => { initializeAuth(); }, []);
 return (
    <Router>
      <div className="flex min-h-screen flex-col">
        <Navbar />
        <div className="flex-1">
          <Routes>
            <Route path="/" element={< ProductList />} />
            <Route path="/product/:id" element={< ProductDetail />} />
            <Route path="/cart" element={< Cartpage />} />
            <Route element={< PrivateRoute />}>
              <Route path="/checkout" element={< CheckoutPage />} />
              <Route path="/orders" element={<OrderHistoryPage />} />
            </Route>
            <Route path="/login" element={< Login />} />
            <Route path="/signup" element={< Signup />} />
          </Routes>
        </div>
        <Footer />
        <ScrollToTop />
      </div>
    </Router>
  );
   
}
 

export default App;

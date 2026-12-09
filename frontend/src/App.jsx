import { BrowserRouter as Router, Route, Routes } from "react-router-dom";
import ProductList from "./pages/productList";
import ProductDetail from "./pages/productDetaills";
import Navbar from "./components/Navbar";
import Cartpage from "./pages/Cartpage";
import CheckoutPage from "./pages/CheckoutPage";
import PrivateRoute from "./components/privateRouter";
import Login from "./pages/Login";
import Signup from "./pages/Singup";
import OrderHistoryPage from "./pages/OrderHistoryPage";

function App() {
 return (
    <Router>
      <Navbar />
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
    </Router>
  );
   
}
 

export default App;

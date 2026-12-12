import {Navigate, Outlet} from "react-router-dom";
import { useAuth } from "../utils/auth";

export default function PrivateRouter({redirectTo="/login"}) {
  const { status } = useAuth();
  if (status === "loading") return <p>Checking your session...</p>;
  if (status === "error") return <p>Unable to check your session. Please reload the page.</p>;
  return status === "authenticated" ? <Outlet /> : <Navigate to={redirectTo} replace />;
}


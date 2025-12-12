import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';
import NotFound from "./pages/OtherPage/NotFound";

import AppLayout from "./layout/AppLayout";
import MarketOverview from "./pages/MarketOverview";
import { ScrollToTop } from "./components/common/ScrollToTop";

import Dashboard from "./pages/Dashboard";
import Positions from "./pages/PositionsRedux";
import Orders from "./pages/OrdersRedux";
import Watchlist from "./pages/WatchlistRedux";
import Account from "./pages/Account";
import AccountSettings from "./pages/AccountSettings";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import InstrumentDetails from "./pages/InstrumentDetails";
import PlaceOrderProfessional from "./pages/PlaceOrderProfessional";
import OptionChainPage from "./pages/OptionChainPage";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthProvider } from "./context/AuthContext";
import "react-toastify/dist/ReactToastify.css";
import { AppWrapper } from "./components/common/PageMeta";
import { SidebarProvider } from "./context/SidebarContext";
import { useEffect } from "react";
import { useDispatch } from "react-redux";
import { initializeAuth } from "./store/slices/authSlice";

// Component to initialize Redux auth
const AuthInitializer: React.FC = () => {
  const dispatch = useDispatch();

  useEffect(() => {
    // Initialize auth immediately when app loads
    dispatch(initializeAuth());
  }, [dispatch]);

  return null;
};

export default function App() {
  return (
    <AppWrapper>
      <AuthProvider>
        <ThemeProvider>
          <SidebarProvider>
            <BrowserRouter>
              <ScrollToTop />
              <AuthInitializer />
              <Routes>
                {/* Trading Dashboard Layout */}
                <Route element={<AppLayout />}>
                  <Route index path="/" element={<Navigate to="/dashboard" replace />} />
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/market" element={<MarketOverview />} />
                  <Route path="/market/instrument/:symbol" element={<InstrumentDetails />} />
                  <Route path="/place-order" element={<PlaceOrderProfessional />} />
                  <Route path="/place-order/:symbol" element={<PlaceOrderProfessional />} />
                  <Route path="/option-chain" element={<OptionChainPage />} />
                  <Route path="/positions" element={<Positions />} />
                  <Route path="/orders" element={<Orders />} />
                  <Route path="/watchlist" element={<Watchlist />} />
                  <Route path="/account" element={<Account />} />
                  <Route path="/account-settings" element={<AccountSettings />} />
                </Route>

                <Route path="/login" element={<Login />} />
                <Route path="/signup" element={<Signup />} />

                {/* Fallback Route */}
                <Route path="*" element={<NotFound />} />
              </Routes>
            </BrowserRouter>
          </SidebarProvider>
        </ThemeProvider>
      </AuthProvider>
      <ToastContainer
        position="top-right"
        autoClose={3000}
        hideProgressBar={false}
        newestOnTop={true}
        closeOnClick
        rtl={false}
        pauseOnFocusLoss={false}
        draggable={false}
        pauseOnHover={false}
        theme="light"
        icon={false}
        closeButton={true}
        limit={3}
      />
    </AppWrapper>
  );
}

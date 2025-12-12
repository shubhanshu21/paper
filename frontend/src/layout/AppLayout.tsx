import { Outlet, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import AppHeader from "./AppHeader";
import { SidebarProvider } from "../context/SidebarContext"; // Keep Provider if Context is used elsewhere, or remove if unused.

const LayoutContent: React.FC = () => {
  const { user: contextUser, isLoading } = useAuth();
  const isAuthenticated = !!contextUser;

  const location = useLocation();
  const isFullWidth = ['/option-chain', '/strategy-builder'].some(path => location.pathname.includes(path));

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="min-h-screen flex flex-col bg-gray-50 dark:bg-gray-900 transition-colors duration-300">
      <AppHeader />
      <main className={`flex-1 w-full mx-auto ${isFullWidth ? 'p-0 max-w-full' : 'max-w-[1920px] p-4 md:p-6 lg:p-8'}`}>
        <Outlet />
      </main>
    </div>
  );
};

const AppLayout: React.FC = () => {
  return (
    // keeping SidebarProvider for now to prevent breaking any child components that might use useSidebar()
    // although sidebar is hidden.
    <SidebarProvider>
      <LayoutContent />
    </SidebarProvider>
  );
};

export default AppLayout;

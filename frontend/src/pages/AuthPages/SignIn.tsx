import PageMeta from "../../components/common/PageMeta";
import AuthLayout from "./AuthPageLayout";
import SignInForm from "../../components/auth/SignInForm";
import { useNavigate } from "react-router";
import { useEffect } from "react";
import { useAuth } from "../../context/AuthContext";

export default function SignIn() {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/dashboard');
    }
  }, [isAuthenticated, navigate]);

  return (
    <>
      <PageMeta
        title="Paper Trading Login | PaperTrading - Trading Dashboard"
        description="Login to your paper trading account"
      />
      <AuthLayout>
        <SignInForm />
      </AuthLayout>
    </>
  );
}
